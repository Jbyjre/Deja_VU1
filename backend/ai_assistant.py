"""The AI assistant: a chat that reads what Deja Vu1 knows and works the printer
inside fixed limits.

The model can only ask for a tool from TOOLS, written as a small ACTION block
of JSON so every provider works the same way. Tools that change something call
the same checked functions as the Printer page's buttons (printer_control.py),
within LIMITS. MODES says what needs a yes first; ending a print early
(HIGH_STAKES) does by default, and prints only start through Confirm Print.
"""

import base64
import json
import os
import threading
import time

import automations
import carve
import cost_calculator
import file_library
import filament_inventory
import insights
import logbook
import maintenance
import modules
import notifications
import print_queue
import printer_control
import slicer_bridge
import storage
import timelapse
import watch_only
# also reached through this module by other files
from assistant_tools import (
    DEFAULT_MODE, HIGH_STAKES, JUMPS, LIMITS, MAX_ACTIONS, MAX_RESULT, MAX_ROUNDS, MODES, Refused,
    STATE_CHARS, WATCH_CONFIRM_S, _FILE_TOOLS, _OFFLINE, _SETTINGS_PATH, _brief_state, _build_model,
    _cut_holes, _edit_model, _explain_error, _files, _guide_text, _gcode, _lib_name, _make_shape,
    _model_info, _now, _open_page, _placed, _print_settings, _shape, _threads, _triangles, _watch,
    _watch_log, watch_picture)
from assistant_chats import (
    _GATES, _card, _chat_path, _ctx, _picture, _save_chat, _thread, chats, clear, reset, stop, view)
from assistant_loop import (
    TOOLS, _NEEDS_PRINTER, _carry_out, _check_allowed, _label, _needs_yes, _price_row, _settings,
    _system, _watch_one, budget, chat, decide, estimate, forget, retry, select, signin, status,
    test, watch_loop, watch_now, watch_once_for_rule, watch_judge, watch_look_picture,
    watch_rehearse, watch_settings, watch_tick, watch_view)


_NEEDS_PRINTER |= {"status", "console", "look", "health", "filament_check"}
