# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
"""with_retry and send_messages refuse a zero attempt count instead of silently doing nothing."""

from unittest.mock import Mock, patch

import pytest

import ozo_meshtastic_tw as app


@pytest.mark.parametrize("attempts", [0, -1])
def test_with_retry_refuses_fewer_than_one_attempt(attempts: int) -> None:
    func = Mock(return_value="ozotest-zz-result")
    with pytest.raises(ValueError, match="attempts"):
        app.with_retry(func, "ozotest-zz-op", attempts, 0)
    func.assert_not_called()


@pytest.mark.parametrize("attempts", [0, -1])
def test_send_messages_refuses_fewer_than_one_attempt(attempts: int) -> None:
    with patch.object(app, "open_interface") as open_interface, pytest.raises(ValueError, match="attempts"):
        app.send_messages({}, ["ozotest-zz-message"], attempts, 0)
    open_interface.assert_not_called()


def test_with_retry_still_returns_on_first_success() -> None:
    assert app.with_retry(lambda: "ozotest-zz-result", "ozotest-zz-op", 1, 0) == "ozotest-zz-result"
