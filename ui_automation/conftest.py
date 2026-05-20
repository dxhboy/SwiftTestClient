import pytest
import logging
import os
from datetime import datetime


def pytest_configure(config):
    """pytest配置钩子"""

    # 创建日志目录
    logs_dir = "logs"
    os.makedirs(logs_dir, exist_ok=True)

    # 生成带时间戳的日志文件名
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_filename = os.path.join(logs_dir, f"ui_automation_{timestamp}.log")

    # 配置根日志记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    # 清除已有的处理器
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # 创建格式化器
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # 文件处理器
    file_handler = logging.FileHandler(log_filename, encoding='utf-8')
    file_handler.setFormatter(formatter)

    # 控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    # 添加处理器到根日志记录器
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    logging.info(f"日志系统初始化完成，日志文件: {log_filename}")


@pytest.fixture
def test_executor(job_data):
    """提供测试执行器实例，自动设置和清理"""
    from test_executor import TestExecutor
    executor = TestExecutor()

    # 设置浏览器并打开基础URL
    executor.setup_browser(job_data)

    yield executor

    # 测试结束后退出驱动
    executor.quit_driver()


@pytest.fixture(scope="session", autouse=True)
def setup_logging():
    """会话级别的日志设置夹具"""
    logging.info("测试会话开始")


def pytest_sessionfinish(session, exitstatus):
    """pytest会话结束钩子"""
    logging.info(f"测试会话结束，退出状态: {exitstatus}")