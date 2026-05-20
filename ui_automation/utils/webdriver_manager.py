from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.edge.options import Options as EdgeOptions
import logging
import os
from typing import Optional, Dict

try:
    from webdriver_manager.chrome import ChromeDriverManager
    from webdriver_manager.firefox import GeckoDriverManager
    from webdriver_manager.microsoft import EdgeChromiumDriverManager
    from webdriver_manager.core.driver_cache import DriverCacheManager

    WEBDRIVER_MANAGER_AVAILABLE = True
except ImportError:
    WEBDRIVER_MANAGER_AVAILABLE = False


class WebDriverManager:
    def __init__(self, webdriver_dir: str = "webdrivers", logs_dir: str = "logs"):
        self.webdriver_dir = webdriver_dir
        self.logs_dir = logs_dir

        # 确保目录存在
        os.makedirs(self.webdriver_dir, exist_ok=True)
        os.makedirs(self.logs_dir, exist_ok=True)

        # 设置日志
        self._setup_logging()

        # 默认配置
        self.default_config = {
            'browser': 'chrome',
            'headless': False,
            'use_webdriver_manager': True,
            'implicit_wait': 10,
            'window_size': '1920,1080',
            'webdriver_dir': self.webdriver_dir
        }

        self.logger.info(f"WebDriver 文件将下载到: {os.path.abspath(self.webdriver_dir)}")
        self.logger.info(f"日志文件将保存到: {os.path.abspath(self.logs_dir)}")

    def _setup_logging(self):
        """设置日志配置"""
        # 创建logger
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(logging.INFO)

        # 避免重复添加handler
        if not self.logger.handlers:
            # 创建formatter
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )

            # 文件handler - 写入到logs文件夹
            log_file = os.path.join(self.logs_dir, 'webdriver_manager.log')
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(logging.INFO)
            file_handler.setFormatter(formatter)

            # 控制台handler
            console_handler = logging.StreamHandler()
            console_handler.setLevel(logging.INFO)
            console_handler.setFormatter(formatter)

            # 添加handler到logger
            self.logger.addHandler(file_handler)
            self.logger.addHandler(console_handler)

    def _get_driver_manager(self, browser: str, webdriver_dir: str):
        """获取指定浏览器的DriverManager实例"""
        cache_manager = DriverCacheManager(root_dir=webdriver_dir)

        if browser == "chrome":
            return ChromeDriverManager(cache_manager=cache_manager)
        elif browser == "firefox":
            return GeckoDriverManager(cache_manager=cache_manager)
        elif browser == "edge":
            return EdgeChromiumDriverManager(cache_manager=cache_manager)
        else:
            raise ValueError(f"不支持的浏览器: {browser}")

    def create_driver(self, browser_config: Optional[Dict] = None):
        """创建WebDriver实例"""
        # 合并配置，优先使用传入的配置
        config = self.default_config.copy()
        if browser_config:
            config.update(browser_config)

        browser = config['browser'].lower()
        headless = config['headless']
        use_webdriver_manager = config['use_webdriver_manager']
        webdriver_dir = config.get('webdriver_dir', self.webdriver_dir)
        self.logger.info(
            f"创建 {browser} 浏览器驱动 (headless: {headless}, 使用webdriver_manager: {use_webdriver_manager})")

        try:
            if browser == "chrome":
                driver = self._create_chrome_driver(headless, use_webdriver_manager, webdriver_dir)
            elif browser == "firefox":
                driver = self._create_firefox_driver(headless, use_webdriver_manager, webdriver_dir)
            elif browser == "edge":
                driver = self._create_edge_driver(headless, use_webdriver_manager, webdriver_dir)
            else:
                raise ValueError(f"不支持的浏览器: {browser}")

            # 设置隐式等待和窗口大小
            driver.implicitly_wait(config['implicit_wait'])
            if not headless:
                driver.maximize_window()
            else:
                window_size = config['window_size'].split(',')
                driver.set_window_size(int(window_size[0]), int(window_size[1]))

            self.logger.info(f"成功创建 {browser} 浏览器驱动")
            return driver

        except Exception as e:
            self.logger.error(f"创建浏览器驱动失败: {e}")
            raise

    def _create_chrome_driver(self, headless: bool, use_webdriver_manager: bool, webdriver_dir: str):
        """创建Chrome浏览器驱动"""
        options = Options()

        # 通用选项
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--remote-debugging-port=9222")

        if headless:
            options.add_argument("--headless")

        # 其他常用选项
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)

        # 决定使用哪种方式启动
        if use_webdriver_manager and WEBDRIVER_MANAGER_AVAILABLE:
            self.logger.info(f"使用 webdriver_manager 启动 Chrome，下载目录: {webdriver_dir}")
            driver_manager = ChromeDriverManager(cache_manager=DriverCacheManager(root_dir=webdriver_dir))
            driver_path = driver_manager.install()
            service = webdriver.ChromeService(executable_path=driver_path)
            return webdriver.Chrome(service=service, options=options)
        else:
            self.logger.info("使用系统 PATH 中的 ChromeDriver")
            return webdriver.Chrome(options=options)

    def _create_firefox_driver(self, headless: bool, use_webdriver_manager: bool, webdriver_dir: str):
        """创建Firefox浏览器驱动"""
        options = FirefoxOptions()

        if headless:
            options.add_argument("--headless")

        # 决定使用哪种方式启动
        if use_webdriver_manager and WEBDRIVER_MANAGER_AVAILABLE:
            self.logger.info(f"使用 webdriver_manager 启动 Firefox，下载目录: {webdriver_dir}")
            driver_manager = GeckoDriverManager(cache_manager=DriverCacheManager(root_dir=webdriver_dir))
            driver_path = driver_manager.install()
            service = webdriver.FirefoxService(executable_path=driver_path)
            return webdriver.Firefox(service=service, options=options)
        else:
            self.logger.info("使用系统 PATH 中的 GeckoDriver")
            return webdriver.Firefox(options=options)

    def _create_edge_driver(self, headless: bool, use_webdriver_manager: bool, webdriver_dir: str):
        """创建Edge浏览器驱动"""
        options = EdgeOptions()

        if headless:
            options.add_argument("--headless")

        # 决定使用哪种方式启动
        if use_webdriver_manager and WEBDRIVER_MANAGER_AVAILABLE:
            self.logger.info(f"使用 webdriver_manager 启动 Edge，下载目录: {webdriver_dir}")
            driver_manager = EdgeChromiumDriverManager(cache_manager=DriverCacheManager(root_dir=webdriver_dir))
            driver_path = driver_manager.install()
            service = webdriver.EdgeService(executable_path=driver_path)
            return webdriver.Edge(service=service, options=options)
        else:
            self.logger.info("使用系统 PATH 中的 EdgeDriver")
            return webdriver.Edge(options=options)

    def get_webdriver_info(self):
        """获取WebDriver目录信息"""
        if os.path.exists(self.webdriver_dir):
            files = os.listdir(self.webdriver_dir)
            return {
                'directory': os.path.abspath(self.webdriver_dir),
                'files': files,
                'file_count': len(files)
            }
        else:
            return {
                'directory': os.path.abspath(self.webdriver_dir),
                'files': [],
                'file_count': 0
            }

    def get_logs_info(self):
        """获取日志目录信息"""
        if os.path.exists(self.logs_dir):
            files = os.listdir(self.logs_dir)
            return {
                'directory': os.path.abspath(self.logs_dir),
                'files': files,
                'file_count': len(files)
            }
        else:
            return {
                'directory': os.path.abspath(self.logs_dir),
                'files': [],
                'file_count': 0
            }

    def cleanup_webdrivers(self):
        """清理WebDriver文件（可选）"""
        try:
            if os.path.exists(self.webdriver_dir):
                import shutil
                shutil.rmtree(self.webdriver_dir)
                self.logger.info(f"已清理WebDriver目录: {self.webdriver_dir}")
                # 重新创建目录
                os.makedirs(self.webdriver_dir, exist_ok=True)
        except Exception as e:
            self.logger.warning(f"清理WebDriver目录失败: {e}")

    def quit_driver(self, driver):
        """退出WebDriver"""
        if driver:
            try:
                driver.quit()
                self.logger.info("浏览器驱动已退出")
            except Exception as e:
                self.logger.warning(f"退出浏览器驱动时出现错误: {e}")


# 兼容旧版本 webdriver-manager 的备选方案
class LegacyWebDriverManager:
    """用于旧版本 webdriver-manager 的兼容类"""

    def __init__(self, webdriver_dir: str = "webdrivers", logs_dir: str = "logs"):
        self.webdriver_dir = webdriver_dir
        self.logs_dir = logs_dir
        os.makedirs(self.webdriver_dir, exist_ok=True)
        os.makedirs(self.logs_dir, exist_ok=True)

        self._setup_logging()

        self.default_config = {
            'browser': 'chrome',
            'headless': False,
            'use_webdriver_manager': True,
            'implicit_wait': 10,
            'window_size': '1920,1080'
        }

    def _setup_logging(self):
        """设置日志配置"""
        self.logger = logging.getLogger(__name__ + "_legacy")
        self.logger.setLevel(logging.INFO)

        if not self.logger.handlers:
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )

            log_file = os.path.join(self.logs_dir, 'webdriver_manager_legacy.log')
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(logging.INFO)
            file_handler.setFormatter(formatter)

            console_handler = logging.StreamHandler()
            console_handler.setLevel(logging.INFO)
            console_handler.setFormatter(formatter)

            self.logger.addHandler(file_handler)
            self.logger.addHandler(console_handler)

    def create_driver(self, browser_config: Optional[Dict] = None):
        """创建WebDriver实例"""
        # 合并配置，优先使用传入的配置
        config = self.default_config.copy()

        if browser_config:
            # 确保 browser_config 是字典
            if isinstance(browser_config, dict):
                config.update(browser_config)
            else:
                self.logger.warning(f"browser_config 不是字典类型: {type(browser_config)}，使用默认配置")

        browser = config['browser'].lower()
        headless = config['headless']
        use_webdriver_manager = config['use_webdriver_manager']
        webdriver_dir = config.get('webdriver_dir', self.webdriver_dir)

        self.logger.info(f"使用兼容模式创建 {browser} 浏览器驱动")

        try:
            # 设置环境变量来指定下载目录
            os.environ['WDM_LOCAL'] = '1'
            os.environ['WDM_PATH'] = self.webdriver_dir

            if browser == "chrome":
                driver = self._create_chrome_driver(headless, use_webdriver_manager)
            elif browser == "firefox":
                driver = self._create_firefox_driver(headless, use_webdriver_manager)
            elif browser == "edge":
                driver = self._create_edge_driver(headless, use_webdriver_manager)
            else:
                raise ValueError(f"不支持的浏览器: {browser}")

            driver.implicitly_wait(config['implicit_wait'])
            if not headless:
                driver.maximize_window()
            else:
                window_size = config['window_size'].split(',')
                driver.set_window_size(int(window_size[0]), int(window_size[1]))

            return driver

        except Exception as e:
            self.logger.error(f"创建浏览器驱动失败: {e}")
            raise

    def _create_chrome_driver(self, headless: bool, use_webdriver_manager: bool):
        """创建Chrome浏览器驱动 - 兼容旧版本"""
        options = Options()
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")

        if headless:
            options.add_argument("--headless")

        if use_webdriver_manager and WEBDRIVER_MANAGER_AVAILABLE:
            self.logger.info("使用兼容模式启动 Chrome")
            driver_path = ChromeDriverManager().install()
            service = webdriver.ChromeService(executable_path=driver_path)
            return webdriver.Chrome(service=service, options=options)
        else:
            return webdriver.Chrome(options=options)

    def _create_firefox_driver(self, headless: bool, use_webdriver_manager: bool):
        """创建Firefox浏览器驱动 - 兼容旧版本"""
        options = FirefoxOptions()
        if headless:
            options.add_argument("--headless")

        if use_webdriver_manager and WEBDRIVER_MANAGER_AVAILABLE:
            self.logger.info("使用兼容模式启动 Firefox")
            driver_path = GeckoDriverManager().install()
            service = webdriver.FirefoxService(executable_path=driver_path)
            return webdriver.Firefox(service=service, options=options)
        else:
            return webdriver.Firefox(options=options)

    def _create_edge_driver(self, headless: bool, use_webdriver_manager: bool):
        """创建Edge浏览器驱动 - 兼容旧版本"""
        options = EdgeOptions()
        if headless:
            options.add_argument("--headless")

        if use_webdriver_manager and WEBDRIVER_MANAGER_AVAILABLE:
            self.logger.info("使用兼容模式启动 Edge")
            driver_path = EdgeChromiumDriverManager().install()
            service = webdriver.EdgeService(executable_path=driver_path)
            return webdriver.Edge(service=service, options=options)
        else:
            return webdriver.Edge(options=options)


# 自动选择合适的管理器
def create_webdriver_manager(webdriver_dir: str = "webdrivers", logs_dir: str = "logs"):
    """创建合适的WebDriver管理器"""
    try:
        # 测试新版本API是否可用
        test_manager = ChromeDriverManager(cache_manager=DriverCacheManager(root_dir=webdriver_dir))
        test_manager.install()
        return WebDriverManager(webdriver_dir, logs_dir)
    except Exception as e:
        logging.getLogger(__name__).warning(f"使用新版本API失败，切换到兼容模式: {e}")
        return LegacyWebDriverManager(webdriver_dir, logs_dir)


# 使用示例
if __name__ == "__main__":
    # 自动创建合适的管理器，指定日志目录
    manager = create_webdriver_manager(webdriver_dir="my_webdrivers", logs_dir="logs")

    # 显示WebDriver和日志信息
    webdriver_info = manager.get_webdriver_info()
    logs_info = manager.get_logs_info()
    print(f"WebDriver目录: {webdriver_info['directory']}")
    print(f"日志目录: {logs_info['directory']}")

    # 测试配置
    test_config = {'browser': 'chrome', 'headless': True}

    try:
        driver = manager.create_driver(test_config)
        driver.get("https://www.baidu.com")
        print(f"页面标题: {driver.title}")
        manager.quit_driver(driver)
    except Exception as e:
        print(f"测试失败: {e}")