# This Python file uses the following encoding: utf-8
"""町中被误判成庭院（page_main）的回归测试。

背景
----
2026-11-11 起的 ``page_main`` 兜底识别用「图鉴 / 商店 / 每日」三个底栏图标组合，
用来兼容庭院皮肤更换。但町中底栏与庭院共用同一组图标，实测町中截图上三个图标
得分分别为 0.98 / 0.998 / 0.93（阈值 0.7），于是 ``page_main`` 与 ``page_town``
同帧命中；两者优先级同为 50，``page_main`` 先注册而胜出。

后果：从町中「返回庭院」时导航器认为已经到达庭院，不再点 ``I_TOWN_GOTO_MAIN``；
任务随后按庭院坐标操作，町中里找不到目标按钮，原地空转约 60s 后由设备卡死守卫
抛 ``GameStuckError``（实例 2026-11-28/29 ``少时之约`` WantedQuests、``一叶禅心``
Hunt，错误截图均为町中）。

本测试钉死两条不变量：
1. ``page_main`` 的识别条件里必须有 ``not_(I_CHECK_TOWN)``；
2. 町中帧（町中标 + 底栏三图标）不得再被判成 ``page_main``，且仍能判出 ``page_town``；
   庭院帧（底栏三图标、无町中标）继续判成 ``page_main``。
"""

import unittest

from tasks.GameUi.assets import GameUiAssets
from tasks.GameUi.matcher import AtomMatcher, NotMatcher
from tasks.GameUi.page import page_main, page_town


class _FakeTask:
    """只提供页面识别需要的 ``appear``。"""

    def __init__(self, visible=()):
        self.visible = set(visible)

    def appear(self, button, **kwargs):
        return button in self.visible


COURTYARD_BOTTOM_ICONS = (
    GameUiAssets.I_MAIN_GOTO_COLLECTION,
    GameUiAssets.I_MAIN_GOTO_MALL,
    GameUiAssets.I_MAIN_GOTO_DAILY,
)


def _negates(target, node) -> bool:
    """matcher 树中是否存在对 ``target`` 取反的节点。"""

    if isinstance(node, NotMatcher):
        child = node.child
        if isinstance(child, AtomMatcher) and child.target is target:
            return True
        return _negates(target, child)
    children = getattr(node, "children", ())
    return any(_negates(target, child) for child in children)


class PageMainTownShadowTests(unittest.TestCase):
    def test_page_main_excludes_town_marker(self):
        self.assertTrue(
            _negates(GameUiAssets.I_CHECK_TOWN, page_main.recognizer),
            "page_main 必须对 I_CHECK_TOWN 取反，否则町中会被误判成庭院",
        )

    def test_town_frame_is_not_main(self):
        task = _FakeTask(set(COURTYARD_BOTTOM_ICONS) | {GameUiAssets.I_CHECK_TOWN})
        self.assertTrue(page_town.recognizer.evaluate(task), "町中帧必须能判出 page_town")
        self.assertFalse(page_main.recognizer.evaluate(task), "町中帧不得判成 page_main")

    def test_courtyard_frame_is_still_main(self):
        task = _FakeTask(COURTYARD_BOTTOM_ICONS)
        self.assertTrue(page_main.recognizer.evaluate(task), "庭院帧仍需判成 page_main")

    def test_main_skin_marker_still_excluded(self):
        task = _FakeTask(set(COURTYARD_BOTTOM_ICONS) | {GameUiAssets.I_CHECK_MAIN_SET})
        self.assertFalse(page_main.recognizer.evaluate(task), "闲庭设置图标命中时不得判成 page_main")

    def test_courtyard_sky_marker_still_main(self):
        task = _FakeTask({GameUiAssets.I_CHECK_MAIN})
        self.assertTrue(page_main.recognizer.evaluate(task), "庭院天空标志单独命中仍判成 page_main")


if __name__ == '__main__':
    unittest.main()
