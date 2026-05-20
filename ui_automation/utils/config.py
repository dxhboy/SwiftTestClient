import configparser
import json
import os


def read_config_to_json_string(config_path):
    """
    读取配置文件并返回JSON字符串格式的配置

    Args:
        config_path: 配置文件路径

    Returns:
        dict: 浏览器配置字典
    """
    config = configparser.ConfigParser()

    # 如果配置文件不存在，返回默认配置
    if not os.path.exists(config_path):
        return get_default_browser_config()

    try:
        config.read(config_path, encoding='utf-8')

        browser_config = {}

        # 读取浏览器配置
        if 'browser' in config:
            browser_config = {
                'browser': config.get('browser', 'browser', fallback='chrome'),
                'headless': config.getboolean('browser', 'headless', fallback=False),
                'use_webdriver_manager': config.getboolean('browser', 'use_webdriver_manager', fallback=True),
                'implicit_wait': config.getint('browser', 'implicit_wait', fallback=10),
                'window_size': config.get('browser', 'window_size', fallback='1920,1080'),
                'webdriver_dir': config.get('browser', 'webdriver_dir', fallback='webdrivers')
            }

        return browser_config

    except Exception as e:
        print(f"读取配置文件失败: {e}")
        return get_default_browser_config()


def get_default_browser_config():
    """获取默认的浏览器配置"""
    return {
        'browser': 'chrome',
        'headless': False,
        'use_webdriver_manager': True,
        'implicit_wait': 10,
        'window_size': '1920,1080',
        'webdriver_dir': 'webdrivers'
    }


def create_sample_config(config_path):
    """创建示例配置文件"""
    config = configparser.ConfigParser()

    config['browser'] = {
        'browser': 'chrome',
        'headless': 'False',
        'use_webdriver_manager': 'True',
        'implicit_wait': '10',
        'window_size': '1920,1080',
        'webdriver_dir': 'webdrivers'
    }

    with open(config_path, 'w', encoding='utf-8') as f:
        config.write(f)

    # print(f"示例配置文件已创建: {config_path}")


if __name__ == "__main__":
    # 测试配置读取
    current_dir = os.path.dirname(os.path.abspath(__file__))
    config_file = os.path.join(current_dir, "config.ini")

    # 如果配置文件不存在，创建示例文件
    if not os.path.exists(config_file):
        create_sample_config(config_file)

    config = read_config_to_json_string(config_file)
    print("浏览器配置:", config)