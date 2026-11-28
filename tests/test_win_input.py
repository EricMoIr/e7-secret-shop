"""Background input: message packing, and what PostMessageBackend posts where. win32gui is faked,
so this runs anywhere."""

import random
import sys
import types

import pytest

from e7shop.win_input import (
    MK_LBUTTON,
    WM_LBUTTONDOWN,
    WM_LBUTTONUP,
    WM_MOUSEMOVE,
    WM_MOUSEWHEEL,
    PostMessageBackend,
    pack_point,
    wheel_wparam,
)

GAME, CHILD = 100, 200


def test_pack_point_puts_x_low_and_y_high():
    assert pack_point(10, 20) == (20 << 16) | 10
    # Negative coordinates (a monitor left of or above the main one) keep their 16-bit two's complement.
    assert pack_point(-1, -2) == (0xFFFE << 16) | 0xFFFF


def test_wheel_wparam_carries_the_signed_delta_in_the_high_word():
    assert wheel_wparam(120) == 120 << 16
    assert wheel_wparam(-120) == (0xFF88 << 16)
    assert wheel_wparam(-120, MK_LBUTTON) == (0xFF88 << 16) | MK_LBUTTON


@pytest.fixture
def win32gui(monkeypatch):
    """A 1000x500 game window at screen (300, 50). With `child` set, it has a child window covering
    its client area from (0, 40), like a game drawing below a toolbar."""
    fake = types.SimpleNamespace(child=False)
    origins = {GAME: (300, 50), CHILD: (300, 90)}
    fake.GetClientRect = lambda hwnd: (0, 0, 1000, 500)
    fake.ClientToScreen = lambda hwnd, p: (p[0] + origins[hwnd][0], p[1] + origins[hwnd][1])
    fake.ScreenToClient = lambda hwnd, p: (p[0] - origins[hwnd][0], p[1] - origins[hwnd][1])

    def child_from_point(hwnd, point, flags):
        if hwnd == GAME and fake.child and point[1] >= 40:
            return CHILD
        return hwnd

    fake.ChildWindowFromPointEx = child_from_point
    monkeypatch.setitem(sys.modules, "win32gui", fake)
    return fake


def make_backend():
    posted, sleeps = [], []
    backend = PostMessageBackend(
        GAME,
        random.Random(1),
        sleep=sleeps.append,
        post_message=lambda hwnd, msg, wparam, lparam: posted.append((hwnd, msg, wparam, lparam)),
    )
    return backend, posted, sleeps


def test_starts_in_the_middle_of_the_window_and_tracks_moves(win32gui):
    backend, posted, _ = make_backend()
    assert backend.position() == (500, 250)
    backend.move(12, 34)
    assert backend.position() == (12, 34)
    assert posted == [(GAME, WM_MOUSEMOVE, 0, pack_point(12, 34))]


def test_click_presses_holds_and_releases_where_the_mouse_is(win32gui):
    backend, posted, sleeps = make_backend()
    backend.move(12, 34)
    backend.click()
    assert posted[1:] == [
        (GAME, WM_LBUTTONDOWN, MK_LBUTTON, pack_point(12, 34)),
        (GAME, WM_LBUTTONUP, 0, pack_point(12, 34)),
    ]
    assert len(sleeps) == 1 and 0.040 <= sleeps[0] <= 0.090


def test_wheel_uses_screen_coordinates(win32gui):
    backend, posted, _ = make_backend()
    backend.move(12, 34)
    backend.wheel(-120)
    assert posted[-1] == (GAME, WM_MOUSEWHEEL, wheel_wparam(-120), pack_point(312, 84))


def test_messages_go_to_the_child_window_under_the_point(win32gui):
    win32gui.child = True
    backend, posted, _ = make_backend()
    backend.move(12, 34)  # above the child: the game window itself
    backend.move(12, 140)  # inside the child, 100 px below its top
    backend.click()
    assert [(hwnd, lparam) for hwnd, _, _, lparam in posted] == [
        (GAME, pack_point(12, 34)),
        (CHILD, pack_point(12, 100)),
        (CHILD, pack_point(12, 100)),
        (CHILD, pack_point(12, 100)),
    ]
