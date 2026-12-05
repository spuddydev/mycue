"""mycue: drive the Corsair iCUE Nexus touchscreen from Python, and build glanceable apps on it."""

from mycue.app import CLOSE, App, Banner, ErrorPage, Page
from mycue.canvas import Canvas, Sketch
from mycue.device import Calibration, Gesture, Nexus, NexusNotFound, Touch
from mycue.display import Display, Log
from mycue.issues import Issues, IssuesLog, issues_widget
from mycue.logpage import Row, ScrollLog
from mycue.media import Picture
from mycue.poll import Poller
from mycue.popup import Popup
from mycue.render import Tile
from mycue.run import run, serve
from mycue.tabs import Slide, Tab
from mycue.theme import Theme
from mycue.widgets import (
    ButtonWidget,
    ClockWidget,
    ErrorWidget,
    MessageWidget,
    PictureWidget,
    StatWidget,
    Widget,
)

__version__ = "0.2.0"

__all__ = [
    "Calibration",
    "Canvas",
    "CLOSE",
    "App",
    "Banner",
    "ButtonWidget",
    "ClockWidget",
    "Display",
    "ErrorPage",
    "ErrorWidget",
    "Gesture",
    "Issues",
    "IssuesLog",
    "Log",
    "MessageWidget",
    "Nexus",
    "NexusNotFound",
    "Page",
    "Picture",
    "PictureWidget",
    "Popup",
    "Poller",
    "Row",
    "ScrollLog",
    "Sketch",
    "Slide",
    "StatWidget",
    "Tab",
    "Theme",
    "Tile",
    "Touch",
    "Widget",
    "issues_widget",
    "run",
    "serve",
]
