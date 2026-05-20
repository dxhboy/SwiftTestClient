import time
import os
import pytest
import logging
import json
import threading
from datetime import datetime
from utils.webdriver_manager import WebDriverManager
from page_objects.base_page import BasePage
from utils.config import read_config_to_json_string


class TestExecutor:
    __test__ = False  # 告诉 pytest 这不是一个测试类

    def __init__(self, webdriver_dir="webdrivers", logs_dir="logs", report_dir="reports"):
        self.driver_manager = WebDriverManager(webdriver_dir=webdriver_dir, logs_dir=logs_dir)
        self.logs_dir = logs_dir
        self.report_dir = report_dir
        self.driver = None
        self.base_page = None
        self._setup_logging()
        self._setup_report_dir()

        # 统一的报告文件名 - 使用固定名称便于重启后识别
        self.report_filename = self._get_latest_report_filename()
        if not self.report_filename:
            self.report_filename = f"test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        self.report_filepath = os.path.join(self.report_dir, self.report_filename)

        # 从现有报告文件加载数据，或初始化新报告
        self.test_report = self._load_existing_report()

        self.test_data = {
            'login': 'testuser',
            'password': 'testpass123'
        }
        # 全局等待配置
        self.wait_config = {
            'default_wait_time': 2,
            'default_element_timeout': 15,
            'page_load_timeout': 30
        }

        # 浏览器状态管理
        self.browser_status = {
            'is_healthy': True,  # 浏览器是否健康状态
            'last_failure_case': None,  # 最后一个失败的用例
            'restart_count': 0,  # 重启次数统计
            'current_case_attempts': 0  # 当前用例尝试次数
        }

        # 当前执行的用例信息
        self.current_case_info = {}
        self.current_case_id = None

        # 暂停控制相关变量
        self._pause_event = threading.Event()  # 用于暂停控制的事件
        self._resume_event = threading.Event()  # 用于恢复控制的事件
        self._is_paused = False  # 暂停状态标志
        self._pause_lock = threading.Lock()  # 暂停状态锁

    def pause_execution(self):
        """暂停测试执行"""
        with self._pause_lock:
            if not self._is_paused:
                self._is_paused = True
                self._pause_event.set()  # 设置暂停事件
                self._resume_event.clear()  # 清除恢复事件
                self.logger.info("测试执行已暂停")

                # 记录暂停状态到报告
                if self.current_case_id:
                    self.current_case_info['paused'] = True
                    self.current_case_info['pause_time'] = datetime.now().isoformat()
                    self._update_case_result(self.current_case_info.copy(), is_retry=False)
            else:
                self.logger.info("测试执行已经处于暂停状态")

    def resume_execution(self):
        """恢复测试执行"""
        with self._pause_lock:
            if self._is_paused:
                self._is_paused = False
                self._pause_event.clear()  # 清除暂停事件
                self._resume_event.set()  # 设置恢复事件
                self.logger.info("测试执行已恢复")

                # 记录恢复状态到报告
                if self.current_case_id:
                    self.current_case_info['paused'] = False
                    self.current_case_info['resume_time'] = datetime.now().isoformat()
                    self._update_case_result(self.current_case_info.copy(), is_retry=False)
            else:
                self.logger.info("测试执行未处于暂停状态")

    def is_paused(self):
        """检查是否处于暂停状态"""
        with self._pause_lock:
            return self._is_paused

    def wait_if_paused(self, timeout=None):
        """
        如果测试处于暂停状态，则等待直到恢复

        Args:
            timeout: 等待超时时间（秒），None表示无限等待
        """
        if self._pause_event.is_set():
            self.logger.info("测试执行暂停中，等待恢复...")
            # 等待恢复事件，或者超时
            resumed = self._resume_event.wait(timeout)
            if resumed:
                self.logger.info("测试执行已恢复，继续执行")
            else:
                self.logger.warning("等待恢复超时")
            return resumed
        return True

    def _check_pause_state(self):
        """检查暂停状态并在需要时等待"""
        return self.wait_if_paused()

    def _get_latest_report_filename(self):
        """获取最新的报告文件名"""
        try:
            if not os.path.exists(self.report_dir):
                return None

            json_files = [f for f in os.listdir(self.report_dir) if f.endswith('.json')]
            if not json_files:
                return None

            # 按修改时间排序，返回最新的文件
            json_files.sort(key=lambda x: os.path.getmtime(os.path.join(self.report_dir, x)), reverse=True)
            return json_files[0]
        except Exception as e:
            self.logger.error(f"获取最新报告文件失败: {e}")
            return None

    def _load_existing_report(self):
        """从现有报告文件加载数据"""
        try:
            if os.path.exists(self.report_filepath):
                with open(self.report_filepath, 'r', encoding='utf-8') as f:
                    existing_report = json.load(f)
                self.logger.info(f"已加载现有报告文件: {self.report_filepath}")
                return existing_report
        except Exception as e:
            self.logger.warning(f"加载现有报告文件失败: {e}，将创建新报告")

        # 如果文件不存在或加载失败，创建新报告结构
        return {
            'environment_info': {},
            'test_execution': {
                'start_time': None,
                'end_time': None,
                'total_cases': 0,
                'passed_cases': 0,
                'failed_cases': 0,
                'browser_restart_count': 0,
                'pauses': []  # 记录暂停事件
            },
            'test_cases': []
        }

    def _setup_logging(self):
        """设置测试执行器的日志配置"""
        os.makedirs(self.logs_dir, exist_ok=True)

        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(logging.INFO)

        if not self.logger.handlers:
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )

            log_file = os.path.join(self.logs_dir, 'test_executor.log')
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(logging.INFO)
            file_handler.setFormatter(formatter)

            console_handler = logging.StreamHandler()
            console_handler.setLevel(logging.INFO)
            console_handler.setFormatter(formatter)

            self.logger.addHandler(file_handler)
            self.logger.addHandler(console_handler)

    def _setup_report_dir(self):
        """设置报告目录"""
        os.makedirs(self.report_dir, exist_ok=True)

    def _get_environment_info(self, job_data):
        """获取环境信息"""
        return {
            'job_id': job_data.get('job_id'),
            'job_name': job_data.get('job_name'),
            'project_id': job_data.get('project_id'),
            'project_name': job_data.get('project_name'),
            'environment_id': job_data.get('environment_id'),
            'environment_name': job_data.get('environment_name'),
            'base_url': job_data.get('base_url'),
            'browser_config': self._get_browser_config(),
            'start_time': datetime.now().isoformat(),
            'system_info': {
                'platform': os.name,
                'working_directory': os.getcwd()
            }
        }

    def _get_browser_config(self):
        """获取浏览器配置，处理可能的格式问题"""
        try:
            current_script_dir = os.path.dirname(os.path.abspath(__file__))
            config_path = os.path.join(current_script_dir, "utils", "config.ini")

            self.logger.info(f"读取配置文件: {config_path}")
            config_json = read_config_to_json_string(config_path)
            self.logger.info(f"原始配置内容: {config_json}")

            if isinstance(config_json, str):
                try:
                    browser_config = json.loads(config_json)
                except json.JSONDecodeError:
                    self.logger.warning("配置不是有效的JSON格式，使用默认配置")
                    browser_config = {}
            elif isinstance(config_json, dict):
                browser_config = config_json
            else:
                self.logger.warning(f"未知的配置格式: {type(config_json)}，使用默认配置")
                browser_config = {}

            if not isinstance(browser_config, dict):
                self.logger.warning("配置不是字典格式，使用默认配置")
                browser_config = {}

            self.logger.info(f"最终浏览器配置: {browser_config}")
            return browser_config

        except Exception as e:
            self.logger.error(f"读取浏览器配置失败: {e}，使用默认配置")
            return {}

    def _initialize_report_file(self, job_data):
        """初始化报告文件，只在第一次执行时调用"""
        try:
            # 如果报告已经初始化过，则跳过
            if self.test_report['environment_info'] and self.test_report['test_execution']['start_time']:
                self.logger.info("报告文件已存在，跳过初始化")
                return True

            # 初始化环境信息
            self.test_report['environment_info'] = self._get_environment_info(job_data)
            self.test_report['test_execution']['start_time'] = datetime.now().isoformat()
            self.test_report['test_execution']['total_cases'] = len(job_data.get('test_cases', []))
            self.test_report['test_execution']['browser_restart_count'] = self.browser_status['restart_count']

            # 写入初始报告结构
            self._save_report_to_file()

            self.logger.info(f"测试报告文件已初始化: {self.report_filepath}")
            return True
        except Exception as e:
            self.logger.error(f"初始化报告文件失败: {e}")
            return False

    def _save_report_to_file(self):
        """保存报告到文件"""
        try:
            with open(self.report_filepath, 'w', encoding='utf-8') as f:
                json.dump(self.test_report, f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            self.logger.error(f"保存报告到文件失败: {e}")
            return False

    def _find_case_index_in_report(self, case_id):
        """在报告中查找用例的索引位置"""
        for index, case in enumerate(self.test_report['test_cases']):
            if case['case_id'] == case_id:
                return index
        return -1

    def _update_case_result(self, case_info, is_retry=False):
        """更新用例结果到内存和文件中"""
        try:
            case_id = case_info['case_id']
            case_index = self._find_case_index_in_report(case_id)

            if case_index >= 0 and is_retry:
                # 重试时更新现有用例记录
                self.test_report['test_cases'][case_index] = case_info
                self.logger.info(f"用例 {case_id} 重试结果已更新，重试次数: {case_info['retry_count']}")
            else:
                # 第一次执行时添加新记录
                self.test_report['test_cases'].append(case_info)
                self.logger.info(f"用例 {case_id} 结果已添加到报告")

            # 更新执行统计
            passed_count = sum(1 for case in self.test_report['test_cases']
                               if case.get('final_result') == 'PASSED')
            failed_count = sum(1 for case in self.test_report['test_cases']
                               if case.get('final_result') in ['FAILED', 'RETRYING'])

            self.test_report['test_execution']['passed_cases'] = passed_count
            self.test_report['test_execution']['failed_cases'] = failed_count
            self.test_report['test_execution']['end_time'] = datetime.now().isoformat()
            self.test_report['test_execution']['browser_restart_count'] = self.browser_status['restart_count']

            # 立即保存到文件
            self._save_report_to_file()

            return True
        except Exception as e:
            self.logger.error(f"更新用例结果失败: {e}")
            return False

    def _finalize_report(self):
        """完成报告，更新最终统计信息"""
        try:
            # 更新最终统计信息
            self.test_report['test_execution']['end_time'] = datetime.now().isoformat()
            self.test_report['test_execution']['browser_restart_count'] = self.browser_status['restart_count']
            self.test_report['test_execution']['final_browser_status'] = 'HEALTHY' if self.browser_status[
                'is_healthy'] else 'UNHEALTHY'

            # 保存到文件
            self._save_report_to_file()

            self.logger.info(f"测试报告已完成: {self.report_filepath}")
            return True
        except Exception as e:
            self.logger.error(f"完成报告失败: {e}")
            return False

    def _initialize_case_report(self, test_case):
        """初始化用例报告"""
        self.current_case_id = test_case['id']

        # 检查是否已经存在该用例的记录
        existing_case_index = self._find_case_index_in_report(test_case['id'])
        if existing_case_index >= 0:
            # 使用已存在的用例记录（重试情况）
            self.current_case_info = self.test_report['test_cases'][existing_case_index].copy()
            self.logger.info(f"用例 {test_case['id']} 已存在，使用现有记录进行重试")
        else:
            # 创建新的用例记录
            self.current_case_info = {
                'case_id': test_case['id'],
                'case_name': test_case['name'],
                'module': test_case.get('module', ''),
                'priority': test_case.get('priority', ''),
                'start_time': datetime.now().isoformat(),
                'end_time': None,
                'retry_count': 0,  # 初始重试次数为0
                'max_retries': test_case.get('retest', 0),
                'final_result': 'RUNNING',  # 初始状态为运行中
                'step_results': [],
                'browser_restarts': self.browser_status['restart_count'],
                'error_message': None,
                'screenshot_path': None,
                'last_attempt_time': datetime.now().isoformat(),
                'paused': False,  # 暂停状态
                'pause_time': None,  # 暂停时间
                'resume_time': None  # 恢复时间
            }

    def _record_step_result(self, step, result, error_message=None, screenshot_path=None):
        """记录步骤执行结果"""
        step_result = {
            'execution_order': step.get('execution_order'),
            'content': step.get('content'),
            'step_type': step.get('step_type'),
            'expected_results': step.get('expected_results'),
            'result': result,
            'timestamp': datetime.now().isoformat(),
            'error_message': error_message,
            'screenshot_path': screenshot_path
        }
        self.current_case_info['step_results'].append(step_result)

    def _update_case_attempt(self, attempt, is_success=False, error_message=None, screenshot_path=None):
        """更新用例尝试结果"""
        self.current_case_info['retry_count'] = attempt - 1  # 重试次数 = 尝试次数 - 1
        self.current_case_info['last_attempt_time'] = datetime.now().isoformat()

        if is_success:
            self.current_case_info['final_result'] = 'PASSED'
            self.current_case_info['end_time'] = datetime.now().isoformat()
            self.current_case_info['error_message'] = None
            self.current_case_info['screenshot_path'] = None
        else:
            self.current_case_info['final_result'] = 'FAILED' if attempt == self.current_case_info[
                'max_retries'] + 1 else 'RETRYING'
            self.current_case_info['error_message'] = error_message
            self.current_case_info['screenshot_path'] = screenshot_path
            # 只有最终失败时才设置结束时间
            if attempt == self.current_case_info['max_retries'] + 1:
                self.current_case_info['end_time'] = datetime.now().isoformat()

        # 更新浏览器重启次数
        self.current_case_info['browser_restarts'] = self.browser_status['restart_count']

        # 更新到报告
        is_retry = attempt > 1  # 如果是第2次及以后的尝试，就是重试
        self._update_case_result(self.current_case_info.copy(), is_retry=is_retry)

    def setup_browser(self, job_data):
        """设置浏览器驱动并打开基础URL"""
        try:
            # 初始化报告文件（只在第一次时初始化）
            if not self._initialize_report_file(job_data):
                self.logger.warning("报告文件初始化失败，但继续执行测试")

            browser_config = self._get_browser_config()
            self.driver = self.driver_manager.create_driver(browser_config)
            self.driver.set_page_load_timeout(self.wait_config['page_load_timeout'])
            self.base_page = BasePage(self.driver, self.logs_dir)

            # 重置浏览器状态（但保持重启计数）
            current_restart_count = self.browser_status['restart_count']
            self.browser_status.update({
                'is_healthy': True,
                'last_failure_case': None,
                'current_case_attempts': 0,
                'restart_count': current_restart_count  # 保持重启计数
            })

            base_url = job_data.get('base_url')
            if base_url:
                self.logger.info(f"打开基础URL: {base_url}")
                self.driver.get(base_url)
                time.sleep(self.wait_config['default_wait_time'])
                return True
            else:
                self.logger.warning("未配置base_url，跳过打开首页步骤")
                return False

        except Exception as e:
            self.logger.error(f"浏览器设置失败: {e}")
            self.browser_status['is_healthy'] = False
            self.quit_driver()
            raise

    def restart_browser(self, job_data):
        """重启浏览器：先退出当前浏览器，然后重新设置"""
        self.logger.info("开始重启浏览器...")

        # 重启前保存当前报告状态
        self._save_report_to_file()

        self.quit_driver()
        time.sleep(2)
        result = self.setup_browser(job_data)
        if result:
            self.browser_status['restart_count'] += 1
            # 更新报告中的重启计数
            self.test_report['test_execution']['browser_restart_count'] = self.browser_status['restart_count']
            self._save_report_to_file()
            self.logger.info(f"浏览器重启成功，总重启次数: {self.browser_status['restart_count']}")
        return result

    def reopen_base_url(self, job_data):
        """重新打开基础URL"""
        if not self.driver:
            self.logger.warning("浏览器驱动未初始化，无法重新打开基础URL")
            return False

        base_url = job_data.get('base_url')
        if not base_url:
            self.logger.warning("未配置base_url，无法重新打开")
            return False

        try:
            self.logger.info(f"重新打开基础URL: {base_url}")
            self.driver.get(base_url)
            time.sleep(self.wait_config['default_wait_time'])
            return True
        except Exception as e:
            self.logger.error(f"重新打开基础URL失败: {e}")
            self.browser_status['is_healthy'] = False
            return False

    def quit_driver(self):
        """退出浏览器驱动"""
        if self.driver:
            try:
                # 退出前保存报告
                self._save_report_to_file()
                self.driver_manager.quit_driver(self.driver)
                self.logger.info("浏览器驱动已退出")
            except Exception as e:
                self.logger.warning(f"退出浏览器驱动时发生错误: {e}")
            finally:
                self.driver = None
                self.base_page = None
                self.browser_status['is_healthy'] = False

    def _check_browser_health(self):
        """检查浏览器健康状态"""
        if not self.driver:
            return False

        try:
            # 简单的健康检查：获取当前URL
            self.driver.current_url
            return True
        except Exception:
            self.browser_status['is_healthy'] = False
            return False

    def _execute_single_test_attempt(self, job_data, test_case, attempt=1):
        """执行单次测试用例尝试"""
        case_id = test_case['id']
        case_name = test_case['name']
        steps = test_case['steps']

        self.logger.info(f"开始执行测试用例尝试 {attempt}: {case_id} - {case_name}")

        # 如果是重试，清空之前的步骤结果（但保留第一次执行的记录在报告中）
        if attempt > 1:
            # 只清空当前内存中的步骤结果，不影响已保存的报告
            self.current_case_info['step_results'] = []

        try:
            # 执行前置步骤
            for prestep in test_case.get('presteps', []):
                # 检查暂停状态
                if not self._check_pause_state():
                    self.logger.warning("测试在暂停状态被中断")
                    return False

                prestep.setdefault('wait_time', self.wait_config['default_wait_time'])
                prestep.setdefault('element_timeout', self.wait_config['default_element_timeout'])
                self.base_page.execute_step(prestep, self.test_data)
                self._record_step_result(prestep, 'PASSED')

            # 执行主要步骤
            for step in sorted(steps, key=lambda x: x['execution_order']):
                # 检查暂停状态
                if not self._check_pause_state():
                    self.logger.warning("测试在暂停状态被中断")
                    return False

                step.setdefault('wait_time', self.wait_config['default_wait_time'])
                step.setdefault('element_timeout', self.wait_config['default_element_timeout'])
                self.base_page.execute_step(step, self.test_data)
                self._record_step_result(step, 'PASSED')

            # 执行后置步骤
            for poststep in test_case.get('poststeps', []):
                # 检查暂停状态
                if not self._check_pause_state():
                    self.logger.warning("测试在暂停状态被中断")
                    return False

                poststep.setdefault('wait_time', self.wait_config['default_wait_time'])
                poststep.setdefault('element_timeout', self.wait_config['default_element_timeout'])
                self.base_page.execute_step(poststep, self.test_data)
                self._record_step_result(poststep, 'PASSED')

            self.logger.info(f"测试用例执行完成: {case_id}")
            return True

        except Exception as e:
            self.logger.error(f"测试用例执行失败 (尝试 {attempt}): {case_id}, 错误: {e}")
            screenshot_path = None
            try:
                screenshot_path = os.path.join(self.logs_dir,
                                               f"screenshot_error_{case_id}_attempt{attempt}_{int(time.time())}.png")
                self.driver.save_screenshot(screenshot_path)
                self.logger.info(f"错误截图已保存: {screenshot_path}")
            except Exception as screenshot_error:
                self.logger.warning(f"无法保存错误截图: {screenshot_error}")

            # 记录失败的步骤
            current_step = None
            for step in steps:
                if step.get('execution_order') == len(self.current_case_info['step_results']) + 1:
                    current_step = step
                    break

            if current_step:
                self._record_step_result(current_step, 'FAILED', str(e), screenshot_path)

            raise

    def execute_test_case(self, job_data, test_case, has_next_case=True):
        """执行单个测试用例，优化后的重试和重启逻辑

        Args:
            job_data: 任务数据
            test_case: 测试用例数据
            has_next_case: 后面是否还有测试用例需要执行
        """
        case_id = test_case['id']
        retest_count = test_case.get('retest', 0)
        reopen_base_url = test_case.get('reopen_base_url', False)

        # 初始化用例报告（会检查是否已存在）
        self._initialize_case_report(test_case)

        self.logger.info(f"开始执行测试用例: {case_id}，重试配置: {retest_count}，重新打开URL: {reopen_base_url}")

        # 1. 前置浏览器准备
        if reopen_base_url:
            self.logger.info(f"用例 {case_id} 配置为重新打开基础URL")
            if not self.reopen_base_url(job_data):
                self.logger.warning(f"重新打开基础URL失败，尝试重启浏览器")
                if not self.restart_browser(job_data):
                    error_msg = f"用例 {case_id} 浏览器重启失败"
                    self._update_case_attempt(1, False, error_msg)
                    raise Exception(error_msg)

        # 2. 执行重试逻辑
        max_attempts = retest_count + 1
        last_exception = None

        for attempt in range(1, max_attempts + 1):
            self.browser_status['current_case_attempts'] = attempt

            try:
                # 如果是重试（不是第一次尝试），重启浏览器
                if attempt > 1:
                    self.logger.info(f"第 {attempt} 次尝试，重启浏览器...")
                    if not self.restart_browser(job_data):
                        raise Exception("浏览器重启失败")
                    # 重启后如果需要重新打开URL
                    if reopen_base_url:
                        self.logger.info("重启后重新打开基础URL")
                        self.reopen_base_url(job_data)

                # 每次尝试前检查浏览器状态
                if not self._check_browser_health():
                    self.logger.warning(f"浏览器状态异常，尝试重启")
                    if not self.restart_browser(job_data):
                        raise Exception("浏览器重启失败")

                success = self._execute_single_test_attempt(job_data, test_case, attempt)
                if success:
                    self.logger.info(f"测试用例 {case_id} 在第 {attempt} 次尝试中执行成功")
                    self._update_case_attempt(attempt, True)
                    return True

            except Exception as e:
                last_exception = e
                self.logger.warning(f"测试用例 {case_id} 第 {attempt} 次尝试失败")

                # 更新重试结果到报告
                screenshot_path = None
                try:
                    screenshot_path = os.path.join(self.logs_dir,
                                                   f"screenshot_error_{case_id}_attempt{attempt}_{int(time.time())}.png")
                    self.driver.save_screenshot(screenshot_path)
                except Exception:
                    pass

                self._update_case_attempt(attempt, False, str(e), screenshot_path)

                if attempt == max_attempts:
                    self.logger.info(f"测试用例 {case_id} 已达到最大重试次数 ({retest_count})")
                    break

                # 重试前的处理
                retry_delay = 3  # 重试前等待时间
                self.logger.info(f"等待 {retry_delay} 秒后重试...")
                time.sleep(retry_delay)

        # 3. 失败后的处理
        self.browser_status.update({
            'is_healthy': self._check_browser_health(),
            'last_failure_case': case_id
        })

        # 如果浏览器不健康且还有后续用例，重启浏览器
        if (not self.browser_status['is_healthy'] and has_next_case):
            self.logger.info(f"浏览器不健康且后面还有用例，准备重启浏览器")
            self.restart_browser(job_data)

        if last_exception:
            raise last_exception
        else:
            raise Exception(f"测试用例 {case_id} 执行失败")


# 测试数据定义（保持不变）
test_job_data = {
    'job_id': 3,
    'job_name': 'demo',
    'project_id': 1,
    'project_name': 'SZ team',
    'environment_id': 1,
    'base_url': "https://vntg-test.pammsystem.com",
    'environment_name': 'HTM Test',
    'test_cases': [
        {
            'id': 'test001',
            'name': '登录测试',
            'module': '登录',
            'retest': 0,  # 失败后不重试
            'reopen_base_url': False,  # 第一个用例不需要重新打开
            'presteps': [],
            'steps': [
                {
                    'execution_order': 1,
                    'content': '输入用户名',
                    'expected_results': '正常输入',
                    'test_data': 'vntg_admin',
                    'locate_ele': 'id="username"',
                    'step_type': 'S1'
                },
                {
                    'execution_order': 2,
                    'content': '输入密码',
                    'expected_results': '正常输入',
                    'test_data': '4jX2Ex!AtfGJ',
                    'locate_ele': 'id="password"',
                    'step_type': 'S1'
                },
                {
                    'execution_order': 3,
                    'content': '点击登录',
                    'expected_results': '正常点击',
                    'test_data': '',
                    'locate_ele': 'XPATH="//button[text()=\'Log in\']"',
                    'step_type': 'S2'
                },
                {
                    'execution_order': 4,
                    'content': '等待页面加载',
                    'expected_results': '页面加载完成',
                    'test_data': '2',
                    'step_type': 'S5',
                    'wait_time': 2
                }
            ],
            'poststeps': [],
            'priority': 'P0'
        },
        {
            'id': 'test002',
            'name': '搜索测试',
            'module': '搜索',
            'retest': 2,  # 失败后重试2次
            'reopen_base_url': True,  # 第二个用例需要重新打开基础URL
            'presteps': [],
            'steps': [
                {
                    'execution_order': 1,
                    'content': '点击money managers',
                    'expected_results': '正常点击',
                    'test_data': '',
                    'locate_ele': 'css=svg[data-icon="hand-holding-dollar"]',
                    'step_type': 'S2'
                },
                {
                    'execution_order': 2,
                    'content': '输入搜索',
                    'expected_results': '正常输入',
                    'test_data': '743013',
                    'locate_ele': 'XPATH="//input[@class=\'search-input form-control form-control-sm\']"',
                    'step_type': 'S1'
                },
                {
                    'execution_order': 3,
                    'content': '等待页面加载',
                    'expected_results': '页面加载完成',
                    'test_data': '2',
                    'step_type': 'S5',
                    'wait_time': 2
                }
            ],
            'poststeps': [],
            'priority': 'P0'
        },
        {
            'id': 'test003',
            'name': '导航测试',
            'module': '导航',
            'retest': 1,  # 失败后重试1次
            'reopen_base_url': False,  # 不需要重新打开URL
            'presteps': [],
            'steps': [
                {
                    'execution_order': 1,
                    'content': '点击仪表板',
                    'expected_results': '正常点击',
                    'test_data': '',
                    'locate_ele': 'css=svg[data-icon="chart-line"]',
                    'step_type': 'S2'
                },
                {
                    'execution_order': 2,
                    'content': '验证页面标题',
                    'expected_results': '标题正确',
                    'test_data': '',
                    'locate_ele': 'XPATH="//h1[contains(text(),\'Dashboard\')]"',
                    'step_type': 'S3'
                }
            ],
            'poststeps': [],
            'priority': 'P1'
        }
    ],
    'total_cases': 3,
    'timestamp': '2025-10-11T03:27:01.892506'
}


class TestUIAutomation:
    @classmethod
    def setup_class(cls):
        """在整个测试类开始前执行一次"""
        cls.executor = TestExecutor(
            webdriver_dir="webdrivers",
            logs_dir="logs",
            report_dir="reports"
        )
        cls.executor.setup_browser(test_job_data)

    @classmethod
    def teardown_class(cls):
        """在整个测试类结束后执行一次"""
        # 完成报告文件
        cls.executor._finalize_report()
        cls.executor.quit_driver()

    @pytest.mark.parametrize("test_case", test_job_data['test_cases'])
    def test_execute_case(self, test_case, request):
        """使用pytest参数化执行所有测试用例"""
        test_cases = test_job_data['test_cases']
        current_index = test_cases.index(test_case)
        has_next_case = current_index < len(test_cases) - 1

        # 简化调用，所有逻辑在 execute_test_case 内部处理
        self.executor.execute_test_case(
            test_job_data,
            test_case,
            has_next_case=has_next_case
        )


def run_tests_with_restart():
    """独立运行测试，优化后的重启逻辑"""
    executor = TestExecutor(
        webdriver_dir="webdrivers",
        logs_dir="logs",
        report_dir="reports"
    )

    webdriver_info = executor.driver_manager.get_webdriver_info()
    logs_info = executor.driver_manager.get_logs_info()
    print(f"WebDriver将下载到: {webdriver_info['directory']}")
    print(f"日志文件将保存到: {logs_info['directory']}")
    print(f"测试报告将保存到: {executor.report_filepath}")

    try:
        if executor.setup_browser(test_job_data):
            test_cases = test_job_data['test_cases']

            for index, test_case in enumerate(test_cases):
                case_id = test_case['id']
                retest_count = test_case.get('retest', 0)
                reopen_base_url = test_case.get('reopen_base_url', False)
                print(f"\n{'=' * 60}")
                print(f"执行测试用例: {case_id}")
                print(f"重试次数: {retest_count}, 重新打开URL: {reopen_base_url}")
                print(f"{'=' * 60}")

                has_next_case = index < len(test_cases) - 1

                try:
                    success = executor.execute_test_case(
                        test_job_data,
                        test_case,
                        has_next_case=has_next_case
                    )
                    if success:
                        print(f"✓ 测试用例 {case_id} 执行成功")
                    else:
                        print(f"✗ 测试用例 {case_id} 执行失败")

                except Exception as e:
                    print(f"✗ 测试用例 {case_id} 执行异常: {e}")
                    # 记录浏览器状态
                    browser_status = executor.browser_status
                    print(f"  浏览器状态: 健康={browser_status['is_healthy']}")
                    print(f"  重启次数={browser_status['restart_count']}")
                    print(f"  尝试次数={browser_status['current_case_attempts']}")
                    continue

            # 执行完成统计
            print(f"\n{'=' * 60}")
            print("测试执行完成统计:")
            print(f"总重启次数: {executor.browser_status['restart_count']}")
            print(f"最后失败用例: {executor.browser_status['last_failure_case']}")
            print(f"浏览器最终状态: {'健康' if executor.browser_status['is_healthy'] else '异常'}")

            # 完成报告文件
            executor._finalize_report()
            print(f"测试报告已保存到: {executor.report_filepath}")
            print(f"{'=' * 60}")

    except Exception as e:
        print(f"测试执行过程中发生严重错误: {e}")
    finally:
        executor.quit_driver()


# 新增：演示暂停功能的示例
def demo_pause_functionality():
    """演示暂停功能的使用"""
    executor = TestExecutor(
        webdriver_dir="webdrivers",
        logs_dir="logs",
        report_dir="reports"
    )

    try:
        if executor.setup_browser(test_job_data):
            print("测试开始执行...")

            # 模拟在第一个用例执行过程中暂停
            import threading

            def pause_after_delay():
                """延迟后暂停测试"""
                time.sleep(5)  # 等待5秒后暂停
                print(">>> 正在暂停测试执行...")
                executor.pause_execution()
                print(">>> 测试已暂停，等待10秒后恢复...")
                time.sleep(10)
                print(">>> 正在恢复测试执行...")
                executor.resume_execution()

            # 启动暂停线程
            pause_thread = threading.Thread(target=pause_after_delay)
            pause_thread.daemon = True
            pause_thread.start()

            # 执行测试用例
            test_cases = test_job_data['test_cases']

            for index, test_case in enumerate(test_cases):
                case_id = test_case['id']
                has_next_case = index < len(test_cases) - 1

                print(f"\n执行测试用例: {case_id}")
                try:
                    executor.execute_test_case(test_job_data, test_case, has_next_case)
                    print(f"✓ 测试用例 {case_id} 执行成功")
                except Exception as e:
                    print(f"✗ 测试用例 {case_id} 执行失败: {e}")

            # 完成报告
            executor._finalize_report()
            print(f"\n测试完成，报告保存到: {executor.report_filepath}")

    except Exception as e:
        print(f"测试执行过程中发生错误: {e}")
    finally:
        executor.quit_driver()


if __name__ == "__main__":
    # 可以选择运行普通测试或演示暂停功能
    choice = input("选择运行模式:\n1. 普通测试\n2. 演示暂停功能\n请输入选择 (1 或 2): ")

    if choice == "2":
        demo_pause_functionality()
    else:
        run_tests_with_restart()