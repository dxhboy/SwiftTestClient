import pytest
import sys


if __name__ == "__main__":
    # 运行所有测试
    pytest_args = [
        "ui_automation/test_executor.py",
        "-v",  # 详细输出
        "--html=report.html",  # 生成HTML报告
        "--self-contained-html",
        "--capture=sys",
        "-s"  # 输出打印信息
    ]

    exit_code = pytest.main(pytest_args)
    sys.exit(exit_code)