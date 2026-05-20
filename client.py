# client.py
import socketio
import requests
import time
import json
import logging
import threading
import socket
import uuid
import os
import platform
from datetime import datetime
import configparser
import base64
from ui_automation.test_executor import TestExecutor

# 确保logs目录存在
if not os.path.exists('logs'):
    os.makedirs('logs')

# 配置日志
log_file = os.path.join('logs', 'client.log')
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class WorkerClient:
    def __init__(self, config_file='config.ini'):
        # 读取配置文件
        self.config = self._load_config(config_file)

        # 从配置文件中获取参数
        self.server_url = self.config.get('server', 'url', fallback='http://localhost:5000')
        self.name = self.config.get('worker', 'name', fallback=None)
        self.heartbeat_interval = self.config.getint('worker', 'heartbeat_interval', fallback=10)

        # 解析capabilities
        capabilities_str = self.config.get('worker', 'capabilities', fallback='{}')
        try:
            default_capabilities = json.loads(capabilities_str)
        except json.JSONDecodeError:
            default_capabilities = {
                'browsers': ['chrome', 'firefox'],
                'max_sessions': 5,
                'platform': 'windows'
            }

        self.capabilities = default_capabilities

        self.worker_id = self._get_persistent_worker_id()
        self.name = self.name or f"Worker-{self.worker_id[:8]}"
        self.is_connected = False
        self.heartbeat_thread = None
        self.stop_heartbeat = False
        self.message_counter = 0  # 消息计数器

        # 测试执行器
        self.test_executor = None
        self.current_job = None
        self.execution_thread = None
        self.stop_execution = False

        # 创建SocketIO客户端
        self.sio = socketio.Client(logger=True, engineio_logger=True)
        self.setup_event_handlers()

    def _load_config(self, config_file):
        """加载配置文件"""
        config = configparser.ConfigParser()

        # 设置默认配置
        config['server'] = {
            'url': 'http://0.0.0.0:5000'
        }
        config['worker'] = {
            'name': '',
            'heartbeat_interval': '10',
            'capabilities': '{"browsers": ["chrome", "firefox"], "max_sessions": 5, "platform": "windows"}'
        }
        config['logging'] = {
            'level': 'INFO'
        }

        # 如果配置文件存在，读取它
        if os.path.exists(config_file):
            config.read(config_file, encoding='utf-8')
            logger.info(f"从配置文件 {config_file} 加载配置")
        else:
            # 如果配置文件不存在，创建默认配置
            with open(config_file, 'w', encoding='utf-8') as f:
                config.write(f)
            logger.info(f"创建默认配置文件 {config_file}")

        # 配置日志级别
        log_level = config.get('logging', 'level', fallback='INFO')
        logging.getLogger().setLevel(getattr(logging, log_level.upper(), logging.INFO))

        return config

    def _get_persistent_worker_id(self):
        """获取持久化的worker_id，确保同一台电脑每次启动使用相同的ID"""
        # 确保logs目录存在
        if not os.path.exists('logs'):
            os.makedirs('logs')

        # 基于机器特征生成唯一但持久的worker_id
        machine_id_file = os.path.join("logs", "worker_id.txt")

        # 如果存在保存的worker_id文件，直接读取
        if os.path.exists(machine_id_file):
            try:
                with open(machine_id_file, 'r', encoding='utf-8') as f:
                    saved_id = f.read().strip()
                if saved_id:
                    logger.info(f"使用保存的worker_id: {saved_id}")
                    return saved_id
            except Exception as e:
                logger.warning(f"读取worker_id文件失败: {e}")

        # 生成新的worker_id（基于机器特征）
        new_worker_id = self._generate_machine_specific_id()

        # 保存到文件
        try:
            with open(machine_id_file, 'w', encoding='utf-8') as f:
                f.write(new_worker_id)
            logger.info(f"生成并保存新的worker_id: {new_worker_id}")
        except Exception as e:
            logger.warning(f"保存worker_id文件失败: {e}")

        return new_worker_id

    def _generate_machine_specific_id(self):
        """基于机器特征生成worker_id"""
        try:
            # 获取机器特征
            hostname = socket.gethostname()
            system_info = platform.system() + platform.release()

            # 获取MAC地址作为唯一标识
            mac = self._get_mac_address()

            # 组合特征生成UUID
            machine_string = f"{hostname}-{system_info}-{mac}"
            import hashlib
            hash_object = hashlib.md5(machine_string.encode())
            return str(uuid.UUID(hash_object.hexdigest()))
        except Exception as e:
            logger.warning(f"生成机器特定ID失败，使用随机UUID: {e}")
            return str(uuid.uuid4())

    def _get_mac_address(self):
        """获取MAC地址"""
        try:
            import uuid
            mac = uuid.getnode()
            return ':'.join(("%012X" % mac)[i:i + 2] for i in range(0, 12, 2))
        except:
            return "unknown-mac"

    def setup_event_handlers(self):
        """设置事件处理器"""

        @self.sio.event
        def connect():
            logger.info("连接到服务端")
            self.is_connected = True
            self.register_worker()

        @self.sio.event
        def disconnect():
            logger.info("从服务端断开连接")
            self.is_connected = False

        @self.sio.event
        def connection_response(data):
            logger.info(f"服务端连接响应: {data}")

        @self.sio.event
        def registration_success(data):
            logger.info(f"注册成功: {data}")
            # 检查是重新连接还是新注册
            action = data.get('action', 'registered')
            if action == 'reconnected':
                logger.info("成功重新连接到现有worker记录")
            else:
                logger.info("新worker注册成功")

        @self.sio.event
        def registration_error(data):
            logger.error(f"注册失败: {data}")

        @self.sio.event
        def heartbeat_ack(data):
            logger.debug(f"心跳确认: {data}")

        @self.sio.event
        def heartbeat_error(data):
            logger.error(f"心跳错误: {data}")

        # 处理服务端发送的消息
        @self.sio.on('server_message')
        def handle_server_message(data):
            """处理服务端发送的消息"""
            message = data.get('message', '')
            message_type = data.get('type', 'info')
            timestamp = data.get('timestamp', '')
            from_source = data.get('from', 'server')

            logger.info(f"[服务端消息] 类型: {message_type}, 内容: {message}, 时间: {timestamp}, 来源: {from_source}")

            # 这里可以根据消息类型进行不同的处理
            if message_type == 'command':
                self.handle_server_command(message)
            elif message_type == 'info':
                self.handle_server_info(message)
            elif message_type == 'warning':
                self.handle_server_warning(message)
            elif message_type == 'job_execution':
                self.handle_job_execution(message)

        @self.sio.on('client_message_response')
        def handle_client_message_response(data):
            """处理客户端消息的响应"""
            status = data.get('status', '')
            original_message = data.get('original_message', '')
            response = data.get('response', '')
            timestamp = data.get('timestamp', '')

            logger.info(f"[消息响应] 状态: {status}, 原始消息: {original_message}, 响应: {response}, 时间: {timestamp}")

        @self.sio.on('broadcast_message')
        def handle_broadcast_message(data):
            """处理广播消息"""
            message = data.get('message', '')
            message_type = data.get('type', 'info')
            timestamp = data.get('timestamp', '')
            from_source = data.get('from', 'server_broadcast')

            logger.info(f"[广播消息] 类型: {message_type}, 内容: {message}, 时间: {timestamp}, 来源: {from_source}")

    def handle_server_command(self, command):
        """处理服务端命令"""
        logger.info(f"执行服务端命令: {command}")
        # 这里可以根据不同的命令执行相应的操作
        if command == 'restart':
            logger.info("收到重启命令")
        elif command == 'status_report':
            self.send_status_report()
        elif command == 'update_capabilities':
            self.send_capabilities()
        elif command == 'pause_execution':
            self.pause_test_execution()
        elif command == 'resume_execution':
            self.resume_test_execution()
        elif command == 'stop_execution':
            self.stop_test_execution()

    def handle_job_execution(self, job_data):
        """处理任务执行命令"""
        logger.info(f"收到任务执行命令: {job_data.get('job_id', 'Unknown')}")
        self.current_job = job_data

        # 在单独的线程中执行测试
        self.execution_thread = threading.Thread(target=self.execute_test_job, args=(job_data,))
        self.execution_thread.daemon = True
        self.execution_thread.start()

    def execute_test_job(self, job_data):
        """执行测试任务"""
        try:
            logger.info(f"开始执行测试任务: {job_data.get('job_name', 'Unknown')}")

            # 发送任务开始执行消息
            self.send_job_start(job_data.get('job_id'))

            # 初始化测试执行器，传入回调函数
            self.test_executor = TestExecutor(
                webdriver_dir="webdrivers",
                logs_dir="logs",
                report_dir="reports",
                step_callback=self.send_step_result,  # 步骤结果回调
                case_callback=self.send_case_result  # 用例结果回调
            )

            # 设置浏览器
            if self.test_executor.setup_browser(job_data):
                test_cases = job_data.get('test_cases', [])
                total_cases = len(test_cases)
                executed_cases = 0
                passed_cases = 0
                failed_cases = 0

                for index, test_case in enumerate(test_cases):
                    # 检查是否停止执行
                    if self.stop_execution:
                        logger.info("收到停止命令，终止测试执行")
                        break

                    case_id = test_case['id']
                    has_next_case = index < len(test_cases) - 1

                    try:
                        logger.info(f"执行测试用例: {case_id}")
                        # 发送用例开始执行消息
                        self.send_case_start(job_data.get('job_id'), job_data.get('project_id'), case_id)

                        # 执行测试用例
                        self.test_executor.execute_test_case(job_data, test_case, has_next_case)

                        passed_cases += 1
                        executed_cases += 1

                    except Exception as e:
                        logger.error(f"测试用例 {case_id} 执行失败: {e}")
                        failed_cases += 1
                        executed_cases += 1

                # 完成测试报告
                self.test_executor._finalize_report()

                # 发送任务完成消息
                job_status = 'COMPLETED' if failed_cases == 0 else 'COMPLETED_WITH_FAILURES'
                self.send_job_completion(
                    job_data.get('job_id'),
                    job_status,
                    total_cases=total_cases,
                    executed_cases=executed_cases,
                    passed_cases=passed_cases,
                    failed_cases=failed_cases
                )

            else:
                error_msg = "浏览器初始化失败"
                logger.error(error_msg)
                self.send_job_completion(job_data.get('job_id'), 'FAILED', error_msg)

        except Exception as e:
            error_msg = f"任务执行异常: {str(e)}"
            logger.error(error_msg)
            self.send_job_completion(job_data.get('job_id'), 'FAILED', error_msg)
        finally:
            if self.test_executor:
                self.test_executor.quit_driver()
                self.test_executor = None
            self.current_job = None

    def send_job_start(self, job_id):
        """发送任务开始执行消息"""
        start_data = {
            'job_id': job_id,
            'worker_id': self.worker_id,
            'timestamp': datetime.utcnow().isoformat(),
            'status': 'STARTED'
        }
        self.sio.emit('job_execution_start', start_data)
        logger.info(f"发送任务开始执行: {job_id}")

    def send_case_start(self, job_id, project_id, case_id):
        """发送用例开始执行消息"""
        start_data = {
            'job_id': job_id,
            'project_id': project_id,
            'case_id': case_id,
            'worker_id': self.worker_id,
            'timestamp': datetime.utcnow().isoformat(),
            'status': 'STARTED'
        }
        self.sio.emit('case_execution_start', start_data)
        logger.info(f"发送用例开始执行: {case_id}")

    def send_step_result(self, step_data):
        """发送步骤执行结果"""
        if not self.is_connected:
            logger.warning("未连接到服务端，无法发送步骤结果")
            return False

        # 添加worker信息
        step_data['worker_id'] = self.worker_id
        step_data['timestamp'] = datetime.utcnow().isoformat()

        logger.info(
            f"发送步骤执行结果:  {step_data.get('execution_order', 'Unknown')} -{step_data.get('step_content', 'Unknown')} - {step_data.get('result', 'Unknown')}")
        self.sio.emit('step_execution_result', step_data)
        return True

    def send_case_result(self, case_data):
        """发送用例执行结果"""
        if not self.is_connected:
            logger.warning("未连接到服务端，无法发送用例结果")
            return False

        # 添加worker信息
        case_data['worker_id'] = self.worker_id
        case_data['timestamp'] = datetime.utcnow().isoformat()

        logger.info(f"发送用例执行结果: {case_data.get('case_id', 'Unknown')} - {case_data.get('status', 'Unknown')}")
        self.sio.emit('case_execution_result', case_data)
        return True

    def send_job_completion(self, job_id, status, message=None, total_cases=0, executed_cases=0, passed_cases=0,
                            failed_cases=0):
        """发送任务完成消息"""
        completion_data = {
            'job_id': job_id,
            'status': status,
            'worker_id': self.worker_id,
            'timestamp': datetime.utcnow().isoformat(),
            'total_cases': total_cases,
            'executed_cases': executed_cases,
            'passed_cases': passed_cases,
            'failed_cases': failed_cases
        }

        if message:
            completion_data['message'] = message

        self.sio.emit('job_execution_complete', completion_data)
        logger.info(f"发送任务完成状态: {job_id} - {status}")

    def pause_test_execution(self):
        """暂停测试执行"""
        if self.test_executor:
            self.test_executor.pause_execution()
            logger.info("测试执行已暂停")
            self.send_message_to_server("测试执行已暂停", 'execution_status')
        else:
            logger.warning("没有正在执行的测试任务")

    def resume_test_execution(self):
        """恢复测试执行"""
        if self.test_executor:
            self.test_executor.resume_execution()
            logger.info("测试执行已恢复")
            self.send_message_to_server("测试执行已恢复", 'execution_status')
        else:
            logger.warning("没有暂停的测试任务")

    def stop_test_execution(self):
        """停止测试执行"""
        self.stop_execution = True
        if self.test_executor:
            self.test_executor.quit_driver()
        logger.info("测试执行已停止")
        self.send_message_to_server("测试执行已停止", 'execution_status')

    def handle_server_info(self, info):
        """处理服务端信息"""
        logger.info(f"服务端信息: {info}")

    def handle_server_warning(self, warning):
        """处理服务端警告"""
        logger.warning(f"服务端警告: {warning}")

    def get_network_info(self):
        """获取网络信息"""
        try:
            hostname = socket.gethostname()
            # 获取本机IP
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip_address = s.getsockname()[0]
            s.close()
            return hostname, ip_address
        except Exception as e:
            logger.warning(f"获取网络信息失败: {e}")
            return "unknown", "127.0.0.1"

    def register_worker(self):
        """注册worker到服务端"""
        hostname, ip_address = self.get_network_info()

        registration_data = {
            'worker_id': self.worker_id,
            'name': self.name,
            'hostname': hostname,
            'ip_address': ip_address,
            'port': 0,
            'capabilities': self.capabilities
        }

        logger.info(f"注册worker: {registration_data}")
        self.sio.emit('register', registration_data)

    def send_heartbeat(self):
        """发送心跳"""
        if self.is_connected:
            heartbeat_data = {
                'worker_id': self.worker_id,
                'timestamp': datetime.utcnow().isoformat()
            }
            self.sio.emit('heartbeat', heartbeat_data)
            logger.debug(f"发送心跳: {self.worker_id}")

    def heartbeat_loop(self):
        """心跳循环"""
        while not self.stop_heartbeat:
            if self.is_connected:
                self.send_heartbeat()
            time.sleep(self.heartbeat_interval)

    # 客户端发送消息给服务端的函数
    def send_message_to_server(self, message, message_type='info'):
        """客户端发送消息给服务端"""
        if not self.is_connected:
            logger.warning("未连接到服务端，无法发送消息")
            return False

        self.message_counter += 1
        message_data = {
            'worker_id': self.worker_id,
            'message': message,
            'type': message_type,
            'message_id': self.message_counter,
            'timestamp': datetime.utcnow().isoformat()
        }

        logger.info(f"[客户端发送] 消息给服务端: {message} (类型: {message_type}, ID: {self.message_counter})")
        self.sio.emit('client_send_message', message_data)
        return True

    def send_status_report(self):
        """发送状态报告给服务端"""
        status_data = {
            'worker_id': self.worker_id,
            'status': 'running',
            'is_executing': self.test_executor is not None,
            'current_job': self.current_job.get('job_id') if self.current_job else None,
            'timestamp': datetime.utcnow().isoformat()
        }

        message = f"状态报告: {json.dumps(status_data, ensure_ascii=False)}"
        self.send_message_to_server(message, 'status')

    def send_capabilities(self):
        """发送能力信息给服务端"""
        message = f"能力信息: {json.dumps(self.capabilities, ensure_ascii=False)}"
        self.send_message_to_server(message, 'capabilities')

    def request_workers_list(self):
        """请求worker列表"""
        if self.is_connected:
            logger.info("请求worker列表")
            self.sio.emit('get_workers')

    def start(self):
        """启动客户端"""
        try:
            logger.info(f"启动worker客户端: {self.name} (ID: {self.worker_id})")
            logger.info(f"服务端地址: {self.server_url}")
            logger.info(f"心跳间隔: {self.heartbeat_interval}秒")

            # 连接服务端
            self.sio.connect(self.server_url)

            # 启动心跳线程
            self.heartbeat_thread = threading.Thread(target=self.heartbeat_loop)
            self.heartbeat_thread.daemon = True
            self.heartbeat_thread.start()

            logger.info("客户端启动完成")

        except Exception as e:
            logger.error(f"启动失败: {str(e)}")

    def stop(self):
        """停止客户端"""
        logger.info("停止客户端...")
        self.stop_heartbeat = True
        self.stop_execution = True

        if self.test_executor:
            self.test_executor.quit_driver()

        if self.is_connected:
            self.sio.disconnect()

        if self.heartbeat_thread and self.heartbeat_thread.is_alive():
            self.heartbeat_thread.join(timeout=5)


def main():
    # 从配置文件创建客户端
    client = WorkerClient(config_file='config.ini')

    try:
        client.start()

        # 等待连接建立
        time.sleep(2)

        # 测试消息发送
        if client.is_connected:
            # 发送测试消息
            client.send_message_to_server("Worker客户端已启动并准备就绪", 'info')
            time.sleep(1)

            # 发送状态报告
            client.send_status_report()
            time.sleep(1)

            # 请求worker列表
            client.request_workers_list()

        # 保持运行
        counter = 0
        while True:
            time.sleep(10)
            counter += 1

            # 每30秒发送一次状态消息
            if counter % 3 == 0 and client.is_connected:
                client.send_status_report()

    except KeyboardInterrupt:
        logger.info("收到停止信号")
    finally:
        client.stop()


if __name__ == '__main__':
    main()