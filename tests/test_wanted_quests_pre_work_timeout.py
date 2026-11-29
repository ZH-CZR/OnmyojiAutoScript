# This Python file uses the following encoding: utf-8
"""悬赏封印 pre_work 空转兜底的回归测试。

背景
----
2026-11-28/29 ``少时之约`` WantedQuests 连续 3 次 ``GameStuckError: Wait too long``：
庭院被误判成「已在庭院」（实际停在町中），``pre_work`` 的 ``while 1`` 里
``I_WQ_SEAL`` / ``I_WQ_DONE`` / ``I_TRACE_ENABLE`` / ``I_UI_BACK_RED`` 全都不命中，
循环只截图不做任何点击，直到设备卡死守卫在约 60s 后抛 ``GameStuckError`` 并重启游戏。

页面误判已在 ``staging/20261129-town-main-detect`` 的 ``page_main`` 修复中解决；
本测试钉死第二层保险：面板 45 秒内没出现时 ``pre_work`` 必须主动返回 ``False``
（任务按既有「Cannot pre-work」分支正常收尾），而不是继续空转。

不变量
------
1. 四个判据全不命中时：``pre_work`` 返回 ``False``，恰好告警一次，等待上限为 45 秒；
2. 正常路径（``I_TRACE_DISABLE`` 命中）：照旧继续到探索页并返回 ``True``，不告警超时。
"""

import unittest
from unittest import mock

import tasks.WantedQuests.script_task as wq
from tasks.GameUi.page import page_exploration, page_main
from tasks.WantedQuests.script_task import ScriptTask


class _TimerInstance(object):
    def __init__(self, seconds, mode):
        self.seconds = seconds
        self.mode = mode
        self._started = False

    def start(self):
        self._started = True
        return self

    def started(self):
        return self._started

    def reset(self):
        self._started = False
        return self

    def reached(self):
        return self.mode == 'immediate'

    def remain(self):
        return 0


class _TimerFactory(object):
    """可控 Timer 替身工厂：``immediate`` 立即到期，``never`` 永不到期。"""

    def __init__(self, mode):
        self.mode = mode
        self.created = []

    def __call__(self, seconds):
        timer = _TimerInstance(seconds, self.mode)
        self.created.append(timer)
        return timer


class _ScriptedWantedQuests(ScriptTask):
    """绕过 Config / Device，只驱动 ``pre_work`` 的面板等待段。"""

    def __init__(self, trace_disable_appears=False):
        # 故意不调用 BaseTask.__init__：这里不需要真实 Config / Device。
        self.trace_disable_appears = trace_disable_appears
        self.visited = []
        # cached_property 走实例字典，直接置位避免访问 self.config
        self.__dict__['special_main'] = False

    def goto_page(self, page, **kwargs):
        self.visited.append(page)

    def screenshot(self):
        pass

    def appear(self, rule, **kwargs):
        return rule is ScriptTask.I_TRACE_DISABLE and self.trace_disable_appears

    def appear_then_click(self, rule, **kwargs):
        return False

    def click(self, click, **kwargs):
        return False

    def ui_click_until_disappear(self, rule, **kwargs):
        return True


class WantedQuestsPreWorkTimeoutTests(unittest.TestCase):
    def _run(self, stub, timer_factory):
        with mock.patch.object(wq, 'Timer', timer_factory), \
                mock.patch.object(wq, 'logger') as mock_logger:
            result = stub.pre_work()
        return result, mock_logger

    def test_timeout_returns_false_instead_of_hanging(self):
        stub = _ScriptedWantedQuests()
        factory = _TimerFactory('immediate')
        result, mock_logger = self._run(stub, factory)

        self.assertFalse(result, '面板等不到时必须返回 False（走既有 Cannot pre-work 收尾）')
        self.assertIn(page_main, stub.visited, '应先回到庭院再找悬赏入口')
        self.assertNotIn(page_exploration, stub.visited, '超时后不应进入探索页')
        self.assertEqual(
            len([c for c in mock_logger.warning.call_args_list
                 if 'quit pre-work to avoid stuck' in str(c)]), 1,
            '超时应恰好告警一次',
        )
        self.assertIn(
            ScriptTask.PRE_WORK_TIMEOUT,
            [timer.seconds for timer in factory.created],
            '面板等待循环应使用 PRE_WORK_TIMEOUT 兜底',
        )
        self.assertEqual(ScriptTask.PRE_WORK_TIMEOUT, 45, '等待上限应为 45 秒')

    def test_normal_path_still_goes_exploration(self):
        stub = _ScriptedWantedQuests(trace_disable_appears=True)
        factory = _TimerFactory('never')
        result, mock_logger = self._run(stub, factory)

        self.assertTrue(result, '正常路径应继续返回 True')
        self.assertIn(page_exploration, stub.visited, '正常路径应进入探索页')
        self.assertEqual(
            [c for c in mock_logger.warning.call_args_list
             if 'quit pre-work to avoid stuck' in str(c)], [],
            '正常路径不应告警超时',
        )


if __name__ == '__main__':
    unittest.main()
