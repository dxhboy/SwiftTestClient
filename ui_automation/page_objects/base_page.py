from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.alert import Alert
from selenium.common.exceptions import TimeoutException, NoSuchFrameException, NoAlertPresentException
import logging
import time
import os
from PIL import Image
import hashlib


class BasePage:
    def __init__(self, driver, logs_dir="logs"):
        self.driver = driver
        self.logs_dir = logs_dir
        self.logger = logging.getLogger(__name__)
        self.wait = WebDriverWait(driver, 10)
        self.default_wait_time = 3  # 默认等待时间（秒）
        self.screenshot_dir = "screenshots"  # 截图保存目录

    def wait_for_element(self, locate_ele, timeout=10):
        """等待元素出现"""
        try:
            locator = self._get_locator(locate_ele)
            return WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located(locator)
            )
        except TimeoutException:
            self.logger.error(f"等待元素超时: {locate_ele} (超时时间: {timeout}秒)")
            raise

    def wait_for_element_clickable(self, locate_ele, timeout=10):
        """等待元素可点击"""
        locator = self._get_locator(locate_ele)
        return WebDriverWait(self.driver, timeout).until(
            EC.element_to_be_clickable(locator)
        )

    def wait_for_element_visible(self, locate_ele, timeout=10):
        """等待元素可见"""
        locator = self._get_locator(locate_ele)
        return WebDriverWait(self.driver, timeout).until(
            EC.visibility_of_element_located(locator)
        )

    def _get_locator(self, locate_ele):
        """解析定位表达式返回定位器和选择器"""
        if locate_ele.lower().startswith('id='):
            selector = locate_ele.split('=', 1)[1].strip('"\'')
            return (By.ID, selector)
        elif locate_ele.lower().startswith('xpath='):
            selector = locate_ele.split('=', 1)[1].strip('"\'')
            return (By.XPATH, selector)
        elif locate_ele.lower().startswith('css='):
            selector = locate_ele.split('=', 1)[1].strip('"\'')
            return (By.CSS_SELECTOR, selector)
        elif locate_ele.lower().startswith('name='):
            selector = locate_ele.split('=', 1)[1].strip('"\'')
            return (By.NAME, selector)
        elif locate_ele.lower().startswith('class='):
            selector = locate_ele.split('=', 1)[1].strip('"\'')
            return (By.CLASS_NAME, selector)
        elif locate_ele.lower().startswith('link_text='):
            selector = locate_ele.split('=', 1)[1].strip('"\'')
            return (By.LINK_TEXT, selector)
        elif locate_ele.lower().startswith('partial_link_text='):
            selector = locate_ele.split('=', 1)[1].strip('"\'')
            return (By.PARTIAL_LINK_TEXT, selector)
        elif locate_ele.lower().startswith('tag_name='):
            selector = locate_ele.split('=', 1)[1].strip('"\'')
            return (By.TAG_NAME, selector)
        else:
            # 默认使用ID定位
            return (By.ID, locate_ele)

    def locate_element(self, locate_ele, timeout=10):
        """根据定位表达式定位元素（带等待）"""
        return self.wait_for_element(locate_ele, timeout)

    def locate_elements(self, locate_ele, timeout=10):
        """定位多个元素"""
        locator = self._get_locator(locate_ele)
        self.wait_for_element(locate_ele, timeout)  # 先等待至少一个元素出现
        return self.driver.find_elements(*locator)

    # ========== 拖放操作 ==========
    def drag_and_drop(self, source_ele, target_ele):
        """拖放元素"""
        source_element = self.locate_element(source_ele)
        target_element = self.locate_element(target_ele)
        ActionChains(self.driver).drag_and_drop(source_element, target_element).perform()
        self.logger.info(f"拖放操作: 从 {source_ele} 到 {target_ele}")

    def drag_and_drop_by_offset(self, source_ele, xoffset, yoffset):
        """按偏移量拖放元素"""
        source_element = self.locate_element(source_ele)
        ActionChains(self.driver).drag_and_drop_by_offset(source_element, xoffset, yoffset).perform()
        self.logger.info(f"拖放操作: 元素 {source_ele} 偏移量 ({xoffset}, {yoffset})")

    # ========== 悬停操作 ==========
    def hover(self, locate_ele):
        """鼠标悬停"""
        element = self.locate_element(locate_ele)
        ActionChains(self.driver).move_to_element(element).perform()
        self.logger.info(f"鼠标悬停: {locate_ele}")

    # ========== 长按操作 ==========
    def long_press(self, locate_ele, duration=2000):
        """长按元素（毫秒）"""
        element = self.locate_element(locate_ele)
        ActionChains(self.driver).click_and_hold(element).pause(duration / 1000).release().perform()
        self.logger.info(f"长按操作: {locate_ele} ({duration}ms)")

    # ========== 滑动操作 ==========
    def swipe(self, start_x, start_y, end_x, end_y, duration=1000):
        """滑动操作"""
        actions = ActionChains(self.driver)
        actions.w3c_actions.pointer_action \
            .move_to_location(start_x, start_y) \
            .pointer_down() \
            .pause(duration / 1000) \
            .move_to_location(end_x, end_y) \
            .pointer_up()
        actions.w3c_actions.perform()
        self.logger.info(f"滑动操作: 从 ({start_x}, {start_y}) 到 ({end_x}, {end_y})")

    # ========== 缩放操作 ==========
    def zoom(self, element_selector, scale=2):
        """缩放操作（模拟双指缩放）"""
        element = self.locate_element(element_selector)

        # 获取元素位置和尺寸
        rect = element.rect
        center_x = rect['x'] + rect['width'] / 2
        center_y = rect['y'] + rect['height'] / 2

        # 创建多点触控动作
        actions = ActionChains(self.driver)
        actions.w3c_actions.devices = [
            actions.w3c_actions.get_pointer_input('touch', 'finger1'),
            actions.w3c_actions.get_pointer_input('touch', 'finger2')
        ]

        # 手指1动作
        finger1 = actions.w3c_actions.devices[0]
        finger1.pointer_action \
            .move_to_location(center_x - 50, center_y) \
            .pointer_down() \
            .move_to_location(center_x - 50 * scale, center_y, duration=1000) \
            .pointer_up()

        # 手指2动作
        finger2 = actions.w3c_actions.devices[1]
        finger2.pointer_action \
            .move_to_location(center_x + 50, center_y) \
            .pointer_down() \
            .move_to_location(center_x + 50 * scale, center_y, duration=1000) \
            .pointer_up()

        actions.w3c_actions.perform()
        self.logger.info(f"缩放操作: 元素 {element_selector}, 比例 {scale}")

    # ========== 键盘操作 ==========
    def keyboard_input(self, locate_ele, text):
        """键盘输入"""
        element = self.locate_element(locate_ele)
        element.clear()
        element.send_keys(text)
        self.logger.info(f"键盘输入: {locate_ele} -> {text}")

    def keyboard_press_key(self, locate_ele, key):
        """按下特定键"""
        element = self.locate_element(locate_ele)
        key_mapping = {
            'enter': Keys.ENTER,
            'tab': Keys.TAB,
            'escape': Keys.ESCAPE,
            'space': Keys.SPACE,
            'backspace': Keys.BACKSPACE,
            'delete': Keys.DELETE,
            'arrow_up': Keys.ARROW_UP,
            'arrow_down': Keys.ARROW_DOWN,
            'arrow_left': Keys.ARROW_LEFT,
            'arrow_right': Keys.ARROW_RIGHT
        }
        key_code = key_mapping.get(key.lower(), key)
        element.send_keys(key_code)
        self.logger.info(f"按键操作: {locate_ele} -> {key}")

    def keyboard_hotkey(self, locate_ele, *keys):
        """组合键操作"""
        element = self.locate_element(locate_ele)
        element.send_keys(*keys)
        self.logger.info(f"组合键操作: {locate_ele} -> {keys}")

    # ========== 刷新页面 ==========
    def refresh_page(self):
        """刷新页面"""
        self.driver.refresh()
        self.logger.info("页面刷新")

    # ========== 窗口/标签页管理 ==========
    def switch_to_window(self, window_handle=None, window_index=None):
        """切换到指定窗口"""
        if window_handle:
            self.driver.switch_to.window(window_handle)
        elif window_index is not None:
            handles = self.driver.window_handles
            if 0 <= window_index < len(handles):
                self.driver.switch_to.window(handles[window_index])
            else:
                raise ValueError(f"窗口索引 {window_index} 超出范围")
        else:
            # 切换到最新窗口
            handles = self.driver.window_handles
            self.driver.switch_to.window(handles[-1])
        self.logger.info(f"切换到窗口: {window_handle or window_index}")

    def close_current_window(self):
        """关闭当前窗口并切换回主窗口"""
        main_window = self.driver.current_window_handle
        self.driver.close()
        # 切换回主窗口
        handles = self.driver.window_handles
        if handles:
            self.driver.switch_to.window(handles[0])
        self.logger.info("关闭当前窗口")

    def open_new_tab(self, url=None):
        """打开新标签页"""
        self.driver.execute_script("window.open();")
        self.switch_to_window(window_index=-1)
        if url:
            self.driver.get(url)
        self.logger.info(f"打开新标签页: {url or '空白页'}")

    def get_window_count(self):
        """获取窗口数量"""
        count = len(self.driver.window_handles)
        self.logger.info(f"当前窗口数量: {count}")
        return count

    # ========== 处理弹窗/对话框 ==========
    def handle_alert(self, action='accept', text=None):
        """处理JavaScript弹窗"""
        try:
            alert = Alert(self.driver)
            if action.lower() == 'accept':
                if text:
                    alert.send_keys(text)
                alert.accept()
                self.logger.info("接受弹窗")
            elif action.lower() == 'dismiss':
                alert.dismiss()
                self.logger.info("取消弹窗")
            elif action.lower() == 'get_text':
                text = alert.text
                self.logger.info(f"获取弹窗文本: {text}")
                return text
        except NoAlertPresentException:
            self.logger.warning("没有找到弹窗")
            return None

    def close_modal_dialog(self, close_button_selector=None):
        """关闭模态对话框"""
        if close_button_selector:
            close_button = self.wait_for_element_clickable(close_button_selector)
            close_button.click()
            self.logger.info(f"通过关闭按钮关闭对话框: {close_button_selector}")
        else:
            # 尝试按ESC键
            ActionChains(self.driver).send_keys(Keys.ESCAPE).perform()
            self.logger.info("通过ESC键关闭对话框")

    # ========== 处理iframe ==========
    def switch_to_iframe(self, iframe_selector):
        """切换到iframe"""
        iframe_element = self.locate_element(iframe_selector)
        self.driver.switch_to.frame(iframe_element)
        self.logger.info(f"切换到iframe: {iframe_selector}")

    def switch_to_default_content(self):
        """切换回主文档"""
        self.driver.switch_to.default_content()
        self.logger.info("切换回主文档")

    def switch_to_parent_frame(self):
        """切换到父级frame"""
        self.driver.switch_to.parent_frame()
        self.logger.info("切换到父级frame")

    # ========== 元素状态验证 ==========
    def verify_element_state(self, locate_ele, state, timeout=10):
        """验证元素状态"""
        locator = self._get_locator(locate_ele)

        state_conditions = {
            'visible': EC.visibility_of_element_located(locator),
            'invisible': EC.invisibility_of_element_located(locator),
            'clickable': EC.element_to_be_clickable(locator),
            'selected': EC.element_to_be_selected(locator),
            'enabled': EC.element_to_be_selected,  # 简化处理
            'disabled': lambda driver: not driver.find_element(*locator).is_enabled(),
            'present': EC.presence_of_element_located(locator),
            'stale': EC.staleness_of(self.locate_element(locate_ele))
        }

        if state not in state_conditions:
            raise ValueError(f"不支持的状态验证: {state}")

        try:
            result = WebDriverWait(self.driver, timeout).until(state_conditions[state])
            self.logger.info(f"元素状态验证成功: {locate_ele} -> {state}")
            return True
        except TimeoutException:
            self.logger.error(f"元素状态验证失败: {locate_ele} -> {state}")
            return False

    # ========== 属性与CSS验证 ==========
    def verify_attribute(self, locate_ele, attribute, expected_value):
        """验证元素属性"""
        element = self.locate_element(locate_ele)
        actual_value = element.get_attribute(attribute)
        assert actual_value == expected_value, \
            f"属性验证失败: {locate_ele}.{attribute}, 期望: {expected_value}, 实际: {actual_value}"
        self.logger.info(f"属性验证成功: {locate_ele}.{attribute} = {expected_value}")

    def verify_css_property(self, locate_ele, property_name, expected_value):
        """验证CSS属性"""
        element = self.locate_element(locate_ele)
        actual_value = element.value_of_css_property(property_name)
        assert actual_value == expected_value, \
            f"CSS属性验证失败: {locate_ele}.{property_name}, 期望: {expected_value}, 实际: {actual_value}"
        self.logger.info(f"CSS属性验证成功: {locate_ele}.{property_name} = {expected_value}")

    # ========== 数量与顺序验证 ==========
    def verify_elements_count(self, locate_ele, expected_count):
        """验证元素数量"""
        elements = self.locate_elements(locate_ele)
        actual_count = len(elements)
        assert actual_count == expected_count, \
            f"元素数量验证失败: {locate_ele}, 期望: {expected_count}, 实际: {actual_count}"
        self.logger.info(f"元素数量验证成功: {locate_ele} 数量 = {expected_count}")

    def verify_elements_order(self, elements_list, expected_order):
        """验证元素顺序"""
        actual_texts = [element.text for element in elements_list]
        assert actual_texts == expected_order, \
            f"元素顺序验证失败, 期望: {expected_order}, 实际: {actual_texts}"
        self.logger.info(f"元素顺序验证成功: {expected_order}")

    # ========== 文本匹配验证 ==========
    def verify_text(self, locate_ele, expected_text, exact_match=True):
        """验证元素文本"""
        element = self.locate_element(locate_ele)
        actual_text = element.text

        if exact_match:
            assert actual_text == expected_text, \
                f"文本验证失败: {locate_ele}, 期望: '{expected_text}', 实际: '{actual_text}'"
        else:
            assert expected_text in actual_text, \
                f"文本包含验证失败: {locate_ele}, 期望包含: '{expected_text}', 实际: '{actual_text}'"

        self.logger.info(f"文本验证成功: {locate_ele} -> '{expected_text}'")

    def verify_value(self, locate_ele, expected_value):
        """验证元素value属性"""
        element = self.locate_element(locate_ele)
        actual_value = element.get_attribute('value')
        assert actual_value == expected_value, \
            f"Value验证失败: {locate_ele}, 期望: '{expected_value}', 实际: '{actual_value}'"
        self.logger.info(f"Value验证成功: {locate_ele} -> '{expected_value}'")

    # ========== 截图与视觉回归 ==========
    def take_screenshot(self, filename=None, element_selector=None):
        """截图"""
        if not os.path.exists(self.screenshot_dir):
            os.makedirs(self.screenshot_dir)

        if filename is None:
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            filename = f"screenshot_{timestamp}.png"

        filepath = os.path.join(self.screenshot_dir, filename)

        if element_selector:
            # 元素截图
            element = self.locate_element(element_selector)
            element.screenshot(filepath)
        else:
            # 全屏截图
            self.driver.save_screenshot(filepath)

        self.logger.info(f"截图保存: {filepath}")
        return filepath

    def compare_screenshots(self, current_screenshot, baseline_screenshot, threshold=0.01):
        """比较截图（简单的视觉回归）"""
        try:
            from PIL import ImageChops
        except ImportError:
            self.logger.warning("PIL未安装，无法进行截图比较")
            return False

        current_img = Image.open(current_screenshot)
        baseline_img = Image.open(baseline_screenshot)

        # 检查尺寸是否相同
        if current_img.size != baseline_img.size:
            self.logger.warning("截图尺寸不同")
            return False

        # 计算差异
        diff = ImageChops.difference(current_img, baseline_img)
        diff_value = sum(diff.convert("L").getdata()) / (255.0 * current_img.size[0] * current_img.size[1])

        is_similar = diff_value <= threshold
        if is_similar:
            self.logger.info(f"截图比较成功，差异值: {diff_value:.4f}")
        else:
            self.logger.warning(f"截图比较失败，差异值: {diff_value:.4f} (阈值: {threshold})")

        return is_similar

    def verify_table_data(self, table_selector, expected_data, **kwargs):
        """验证表格数据
        Args:
            table_selector: 表格选择器
            expected_data: 期望数据列表
            **kwargs: 其他参数
                - check_columns: 要检查的列索引或列名列表
                - header_selector: 表头选择器
                - row_selector: 行选择器，默认为 'tbody tr'
                - cell_selector: 单元格选择器，默认为 'td'
                - contains_match: 是否使用包含匹配而非精确匹配
                - ignore_order: 是否忽略行顺序
                - case_sensitive: 是否区分大小写
        """
        try:
            table_element = self.locate_element(table_selector)

            # 获取配置参数
            check_columns = kwargs.get('check_columns', [])
            header_selector = kwargs.get('header_selector', 'thead th')
            row_selector = kwargs.get('row_selector', 'tbody tr')
            cell_selector = kwargs.get('cell_selector', 'td')
            contains_match = kwargs.get('contains_match', False)
            ignore_order = kwargs.get('ignore_order', False)
            case_sensitive = kwargs.get('case_sensitive', True)

            # 获取表头信息（如果有）
            headers = []
            try:
                header_elements = table_element.find_elements(By.CSS_SELECTOR, header_selector)
                headers = [header.text.strip() for header in header_elements if header.text.strip()]
            except:
                self.logger.info("未找到表头或表头选择器无效")

            # 获取所有数据行
            row_elements = table_element.find_elements(By.CSS_SELECTOR, row_selector)
            actual_data = []

            for row_index, row in enumerate(row_elements):
                # 获取行中的所有单元格
                cell_elements = row.find_elements(By.CSS_SELECTOR, cell_selector)
                row_data = []

                for col_index, cell in enumerate(cell_elements):
                    cell_text = cell.text.strip()
                    if not case_sensitive:
                        cell_text = cell_text.lower()

                    # 如果指定了要检查的列，则只收集这些列的数据
                    if check_columns:
                        if col_index in check_columns or (headers and headers[col_index] in check_columns):
                            row_data.append(cell_text)
                    else:
                        row_data.append(cell_text)

                if row_data:  # 只添加非空行
                    actual_data.append(row_data)

            self.logger.info(f"表格实际数据: {actual_data}")
            self.logger.info(f"表格期望数据: {expected_data}")

            # 数据验证
            if ignore_order:
                # 忽略顺序的验证
                expected_data_sorted = sorted([tuple(row) for row in expected_data])
                actual_data_sorted = sorted([tuple(row) for row in actual_data])
                assert expected_data_sorted == actual_data_sorted, \
                    f"表格数据不匹配(忽略顺序)\n期望: {expected_data_sorted}\n实际: {actual_data_sorted}"
            else:
                # 顺序敏感的验证
                if contains_match:
                    # 包含匹配验证
                    for i, (expected_row, actual_row) in enumerate(zip(expected_data, actual_data)):
                        for j, (expected_cell, actual_cell) in enumerate(zip(expected_row, actual_row)):
                            if not case_sensitive:
                                expected_cell = expected_cell.lower()
                            assert expected_cell in actual_cell, \
                                f"第{i + 1}行第{j + 1}列数据不匹配\n期望包含: '{expected_cell}'\n实际: '{actual_cell}'"
                else:
                    # 精确匹配验证
                    assert actual_data == expected_data, \
                        f"表格数据不匹配\n期望: {expected_data}\n实际: {actual_data}"

            self.logger.info("表格数据验证成功")
            return True

        except Exception as e:
            self.logger.error(f"表格数据验证失败: {str(e)}")
            raise

    def verify_table_row_count(self, table_selector, expected_count, row_selector='tbody tr'):
        """验证表格行数"""
        try:
            table_element = self.locate_element(table_selector)
            row_elements = table_element.find_elements(By.CSS_SELECTOR, row_selector)
            actual_count = len(row_elements)

            assert actual_count == expected_count, \
                f"表格行数不匹配: 期望 {expected_count} 行，实际 {actual_count} 行"

            self.logger.info(f"表格行数验证成功: {actual_count} 行")
            return True

        except Exception as e:
            self.logger.error(f"表格行数验证失败: {str(e)}")
            raise

    def verify_table_headers(self, table_selector, expected_headers, header_selector='thead th'):
        """验证表格表头"""
        try:
            table_element = self.locate_element(table_selector)
            header_elements = table_element.find_elements(By.CSS_SELECTOR, header_selector)
            actual_headers = [header.text.strip() for header in header_elements]

            assert actual_headers == expected_headers, \
                f"表格表头不匹配\n期望: {expected_headers}\n实际: {actual_headers}"

            self.logger.info(f"表格表头验证成功: {actual_headers}")
            return True

        except Exception as e:
            self.logger.error(f"表格表头验证失败: {str(e)}")
            raise

    def verify_table_cell_value(self, table_selector, row_index, col_index, expected_value,
                                row_selector='tbody tr', cell_selector='td', contains_match=False):
        """验证特定单元格的值"""
        try:
            table_element = self.locate_element(table_selector)
            row_elements = table_element.find_elements(By.CSS_SELECTOR, row_selector)

            assert row_index < len(row_elements), f"行索引 {row_index} 超出范围，表格只有 {len(row_elements)} 行"

            row = row_elements[row_index]
            cell_elements = row.find_elements(By.CSS_SELECTOR, cell_selector)

            assert col_index < len(cell_elements), f"列索引 {col_index} 超出范围，该行只有 {len(cell_elements)} 列"

            actual_value = cell_elements[col_index].text.strip()

            if contains_match:
                assert expected_value in actual_value, \
                    f"单元格({row_index},{col_index})值不匹配\n期望包含: '{expected_value}'\n实际: '{actual_value}'"
            else:
                assert actual_value == expected_value, \
                    f"单元格({row_index},{col_index})值不匹配\n期望: '{expected_value}'\n实际: '{actual_value}'"

            self.logger.info(f"单元格({row_index},{col_index})验证成功: '{actual_value}'")
            return True

        except Exception as e:
            self.logger.error(f"单元格验证失败: {str(e)}")
            raise

    def verify_table_contains_row(self, table_selector, expected_row_data, **kwargs):
        """验证表格包含特定行数据"""
        try:
            table_element = self.locate_element(table_selector)

            row_selector = kwargs.get('row_selector', 'tbody tr')
            cell_selector = kwargs.get('cell_selector', 'td')
            check_columns = kwargs.get('check_columns', [])
            case_sensitive = kwargs.get('case_sensitive', True)

            row_elements = table_element.find_elements(By.CSS_SELECTOR, row_selector)

            found = False
            for row in row_elements:
                cell_elements = row.find_elements(By.CSS_SELECTOR, cell_selector)
                row_data = []

                for col_index, cell in enumerate(cell_elements):
                    cell_text = cell.text.strip()
                    if not case_sensitive:
                        cell_text = cell_text.lower()

                    if check_columns:
                        if col_index in check_columns:
                            row_data.append(cell_text)
                    else:
                        row_data.append(cell_text)

                # 准备期望数据进行比较
                expected_row = expected_row_data.copy()
                if not case_sensitive:
                    expected_row = [str(cell).lower() for cell in expected_row]

                if row_data == expected_row:
                    found = True
                    break

            assert found, f"未找到期望的行数据: {expected_row_data}"

            self.logger.info(f"表格包含行数据验证成功: {expected_row_data}")
            return True

        except Exception as e:
            self.logger.error(f"表格包含行数据验证失败: {str(e)}")
            raise

    def verify_table_sorted(self, table_selector, sort_column, ascending=True, **kwargs):
        """验证表格按指定列排序"""
        try:
            table_element = self.locate_element(table_selector)

            row_selector = kwargs.get('row_selector', 'tbody tr')
            cell_selector = kwargs.get('cell_selector', 'td')
            header_selector = kwargs.get('header_selector', 'thead th')
            data_type = kwargs.get('data_type', 'text')  # text, number, date

            # 获取列索引
            col_index = sort_column
            if isinstance(sort_column, str):
                # 如果是列名，查找对应的索引
                header_elements = table_element.find_elements(By.CSS_SELECTOR, header_selector)
                col_index = -1
                for i, header in enumerate(header_elements):
                    if header.text.strip() == sort_column:
                        col_index = i
                        break
                if col_index == -1:
                    raise ValueError(f"未找到列名: {sort_column}")

            # 获取指定列的数据
            row_elements = table_element.find_elements(By.CSS_SELECTOR, row_selector)
            column_data = []

            for row in row_elements:
                cell_elements = row.find_elements(By.CSS_SELECTOR, cell_selector)
                if col_index < len(cell_elements):
                    cell_text = cell_elements[col_index].text.strip()

                    # 根据数据类型转换
                    if data_type == 'number':
                        # 移除数字中的逗号等分隔符
                        cell_text = ''.join(filter(lambda x: x.isdigit() or x == '.', cell_text))
                        if cell_text:
                            column_data.append(float(cell_text))
                        else:
                            column_data.append(0.0)
                    else:
                        column_data.append(cell_text)

            # 验证排序
            sorted_data = sorted(column_data, reverse=not ascending)
            if data_type == 'number':
                # 对数字数据进行四舍五入比较，避免浮点数精度问题
                actual_sorted = [round(x, 6) for x in column_data]
                expected_sorted = [round(x, 6) for x in sorted_data]
            else:
                actual_sorted = column_data
                expected_sorted = sorted_data

            assert actual_sorted == expected_sorted, \
                f"表格排序验证失败\n列 {sort_column} {'升序' if ascending else '降序'}\n实际: {actual_sorted}\n期望: {expected_sorted}"

            self.logger.info(f"表格排序验证成功: 列 {sort_column} {'升序' if ascending else '降序'}")
            return True

        except Exception as e:
            self.logger.error(f"表格排序验证失败: {str(e)}")
            raise
    # ========== 主执行方法 ==========
    def execute_step(self, step, test_data=None):
        """执行单个步骤（增强版，包含所有操作类型）"""
        content = step['content']
        locate_ele = step.get('locate_ele', '')
        step_type = step.get('step_type', 'S1')
        data = step.get('test_data', '')
        additional_data = step.get('additional_data', {})

        # 获取步骤特定的等待时间
        wait_time = step.get('wait_time', self.default_wait_time)
        element_timeout = step.get('element_timeout', 10)

        # 处理测试数据中的变量
        if data and isinstance(data, str) and data.startswith('${') and data.endswith('}'):
            variable = data[2:-1]
            data = test_data.get(variable, data) if test_data else data

        self.logger.info(f"执行步骤: {content}, 类型: {step_type}, 定位: {locate_ele}, 数据: {data}")

        try:
            # 步骤执行前的等待
            if wait_time > 0:
                self.logger.info(f"步骤执行前等待 {wait_time} 秒")
                time.sleep(wait_time)

            # 基础操作类型
            if step_type == 'S1':  # 输入操作
                element = self.locate_element(locate_ele, element_timeout)
                element.clear()
                element.send_keys(data)
            elif step_type == 'S2':  # 点击操作
                element = self.wait_for_element_clickable(locate_ele, element_timeout)
                element.click()
            elif step_type == 'S3':  # 验证操作
                element = self.locate_element(locate_ele, element_timeout)
                assert element.is_displayed(), f"元素未显示: {locate_ele}"

            # 新增操作类型
            elif step_type == 'S4':  # 导航操作
                self.driver.get(data)
                self.logger.info(f"导航到URL: {data}")
            elif step_type == 'S5':  # 显式等待操作
                self.logger.info(f"执行显式等待 {data} 秒")
                time.sleep(float(data))
            elif step_type == 'S6':  # 等待元素出现
                self.wait_for_element(locate_ele, element_timeout)
                self.logger.info(f"元素已出现: {locate_ele}")
            elif step_type == 'S7':  # 拖放操作
                target_ele = additional_data.get('target_element', data)
                self.drag_and_drop(locate_ele, target_ele)
            elif step_type == 'S8':  # 悬停操作
                self.hover(locate_ele)
            elif step_type == 'S9':  # 长按操作
                duration = additional_data.get('duration', 2000)
                self.long_press(locate_ele, duration)
            elif step_type == 'S10':  # 滑动操作
                coords = data.split(',')
                if len(coords) == 4:
                    self.swipe(int(coords[0]), int(coords[1]), int(coords[2]), int(coords[3]))
                else:
                    raise ValueError("滑动坐标格式错误，应为: start_x,start_y,end_x,end_y")
            elif step_type == 'S11':  # 缩放操作
                scale = float(data) if data else 2.0
                self.zoom(locate_ele, scale)
            elif step_type == 'S12':  # 键盘输入
                self.keyboard_input(locate_ele, data)
            elif step_type == 'S13':  # 刷新页面
                self.refresh_page()
            elif step_type == 'S14':  # 窗口切换
                if data.isdigit():
                    self.switch_to_window(window_index=int(data))
                else:
                    self.switch_to_window(window_handle=data)
            elif step_type == 'S15':  # 处理弹窗
                self.handle_alert(action=data, text=additional_data.get('alert_text'))
            elif step_type == 'S16':  # 处理iframe
                if data.lower() == 'default':
                    self.switch_to_default_content()
                elif data.lower() == 'parent':
                    self.switch_to_parent_frame()
                else:
                    self.switch_to_iframe(data)
            elif step_type == 'S17':  # 元素状态验证
                self.verify_element_state(locate_ele, data, element_timeout)
            elif step_type == 'S18':  # 属性验证
                attr_name = additional_data.get('attribute_name', '')
                self.verify_attribute(locate_ele, attr_name, data)
            elif step_type == 'S19':  # CSS验证
                css_property = additional_data.get('css_property', '')
                self.verify_css_property(locate_ele, css_property, data)
            elif step_type == 'S20':  # 数量验证
                expected_count = int(data)
                self.verify_elements_count(locate_ele, expected_count)
            elif step_type == 'S21':  # 文本验证
                exact_match = additional_data.get('exact_match', True)
                self.verify_text(locate_ele, data, exact_match)
            elif step_type == 'S22':  # 截图操作
                element_selector = additional_data.get('element_selector')
                self.take_screenshot(data, element_selector)
            # 表格数据校验步骤类型
            elif step_type == 'S23':  # 表格数据验证
                expected_data = additional_data.get('expected_data', [])
                if isinstance(expected_data, str) and expected_data.startswith('${') and expected_data.endswith('}'):
                    variable = expected_data[2:-1]
                    expected_data = test_data.get(variable, expected_data) if test_data else expected_data

                self.verify_table_data(
                    locate_ele,
                    expected_data,
                    check_columns=additional_data.get('check_columns', []),
                    header_selector=additional_data.get('header_selector', 'thead th'),
                    row_selector=additional_data.get('row_selector', 'tbody tr'),
                    cell_selector=additional_data.get('cell_selector', 'td'),
                    contains_match=additional_data.get('contains_match', False),
                    ignore_order=additional_data.get('ignore_order', False),
                    case_sensitive=additional_data.get('case_sensitive', True)
                )

            elif step_type == 'S24':  # 表格行数验证
                expected_count = int(data)
                self.verify_table_row_count(
                    locate_ele,
                    expected_count,
                    row_selector=additional_data.get('row_selector', 'tbody tr')
                )

            elif step_type == 'S25':  # 表格表头验证
                expected_headers = additional_data.get('expected_headers', [])
                self.verify_table_headers(
                    locate_ele,
                    expected_headers,
                    header_selector=additional_data.get('header_selector', 'thead th')
                )

            elif step_type == 'S26':  # 单元格值验证
                row_index = additional_data.get('row_index', 0)
                col_index = additional_data.get('col_index', 0)
                self.verify_table_cell_value(
                    locate_ele,
                    row_index,
                    col_index,
                    data,
                    row_selector=additional_data.get('row_selector', 'tbody tr'),
                    cell_selector=additional_data.get('cell_selector', 'td'),
                    contains_match=additional_data.get('contains_match', False)
                )

            elif step_type == 'S27':  # 表格包含行验证
                expected_row_data = additional_data.get('expected_row_data', [])
                self.verify_table_contains_row(
                    locate_ele,
                    expected_row_data,
                    row_selector=additional_data.get('row_selector', 'tbody tr'),
                    cell_selector=additional_data.get('cell_selector', 'td'),
                    check_columns=additional_data.get('check_columns', []),
                    case_sensitive=additional_data.get('case_sensitive', True)
                )

            elif step_type == 'S28':  # 表格排序验证
                sort_column = additional_data.get('sort_column', 0)
                ascending = additional_data.get('ascending', True)
                self.verify_table_sorted(
                    locate_ele,
                    sort_column,
                    ascending,
                    row_selector=additional_data.get('row_selector', 'tbody tr'),
                    cell_selector=additional_data.get('cell_selector', 'td'),
                    header_selector=additional_data.get('header_selector', 'thead th'),
                    data_type=additional_data.get('data_type', 'text')
                )

            else:
                raise ValueError(f"未知的步骤类型: {step_type}")

            # 步骤执行后的等待
            post_wait = step.get('post_wait_time', 0)
            if post_wait > 0:
                self.logger.info(f"步骤执行后等待 {post_wait} 秒")
                time.sleep(post_wait)

            self.logger.info(f"步骤执行成功: {content}")
            return True

        except Exception as e:
            self.logger.error(f"步骤执行失败: {content}, 错误: {str(e)}")
            # 失败时截图
            self.take_screenshot(f"error_{content.replace(' ', '_')}.png")
            raise