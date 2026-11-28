"""
Defines the main script of the GAUL SAS.
This is where the program begins and ends.

For consistent runs, pease execute with the repo's provided run.sh script.
"""
import os
import platform

from datetime import datetime
import queue
import threading
from collections.abc import Sequence
import signal

# For proper logging
import logging

# pyqt shit
import OpenGL
from PyQt6 import QtGui
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

import pyqtgraph as pg

from qt_material import apply_stylesheet

# custom local modules in the lib directory
from lib.mainwindow import MyWindow
from lib.data_manager import DataManager
from lib.receiver import run_receiver
from lib.config import SERIAL_PORT, BAUD_RATE, SOURCE_SYSTEM
from lib.logger import MyLogger

from lib.server_connection import ServerConnection
from lib.protocol import Data

from lib.cli import configure_args



## Below are global variables or configurations
OpenGL.USE_ACCELERATE = False
pg.setConfigOption('useOpenGL', True)

if platform.system() == 'Linux':
    os.environ["QT_QPA_PLATFORM"] = "xcb"
os.environ["MESA_GL_VERSION_OVERRIDE"] = "3.3"


fmt = QtGui.QSurfaceFormat()
fmt.setRenderableType(QtGui.QSurfaceFormat.RenderableType.OpenGL)
fmt.setProfile(QtGui.QSurfaceFormat.OpenGLContextProfile.CompatibilityProfile)
fmt.setDepthBufferSize(24)
QtGui.QSurfaceFormat.setDefaultFormat(fmt)


# Gets the logger
logger = logging.getLogger(__name__)


def install_signal_handlers(app: QApplication) -> QTimer:
    """
    Makes SIGINT and SIGTERM quit the Qt app, like it should.
    One SIGINT (CTRL+C) makes the app go into shutdown.
    A second one kills it without asking.
    """
    requested = False

    # frame is underscored because it goes unused, which pylint hates
    # clean code type shit
    def handle(signum: int, _frame: object) -> None:
        nonlocal requested
        if requested:
            os._exit(128 + signum)
        requested = True
        app.quit()

    signal.signal(signal.SIGINT, handle)
    signal.signal(signal.SIGTERM, handle)

    timer = QTimer()
    timer.timeout.connect(lambda: None)
    timer.start(200)
    return timer

def _on_samples(entries: list[Data]) -> None:
    """
    The callable that handles all sample pushes from the rocket server
    """
    logger.debug("%s samples", entries)


def main(argv: Sequence[str] | None = None) -> int:
    """
    The entry point function of the SAS
    """

    # gets the argv into usable args
    args = configure_args(argv)

    logging.basicConfig(
                level=args.log_level,
                filename=args.log_file,
                format="%(asctime)s %(levelname)-8s %(threadName)s %(name)s: %(message)s"
            )

    server_conn = ServerConnection(args.server_addr, args.server_port, _on_samples)

    os.environ["QT_AUTOSCREENSCALE_FACTOR"] = "1"

    data_queue = queue.Queue()


    # Création du thread de la fonction receiver
    stop = threading.Event()

    thread = threading.Thread(
        target=run_receiver,
        args=(SERIAL_PORT, SOURCE_SYSTEM, BAUD_RATE, data_queue, stop)
    )


    # Création de l'interface
    QtGui.QSurfaceFormat.setDefaultFormat(QtGui.QSurfaceFormat())

    app = QApplication([])
    apply_stylesheet(app, theme="dark_red.xml")

    window = MyWindow()
    _wake_timer = install_signal_handlers(app)

    # Création des fichiers
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    logs_dir = os.path.join(base_dir, "logs")
    os.makedirs(logs_dir, exist_ok=True)

    maintenant = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    nom_fichier_booster = os.path.join(logs_dir, "booster_" + maintenant + ".csv")
    nom_fichier_sustainer = os.path.join(logs_dir, "sustainer_" + maintenant + ".csv")


    # Création des instances
    logger_booster = MyLogger(nom_fichier_booster)
    logger_sustainer = MyLogger(nom_fichier_sustainer)


    # Création de Data Manager
    data_manager = DataManager(logger_sustainer, logger_booster, data_queue)

    data_manager.signal_booster.connect(window.page_booster.update_dico)
    data_manager.signal_sustainer.connect(window.page_sustainer.update_dico)
    data_manager.signal_freq.connect(window.page_booster.update_freq)
    data_manager.signal_freq.connect(window.page_sustainer.update_freq)
    data_manager.signal_booster.connect(window.page_belle_booster.update_dico)
    data_manager.signal_sustainer.connect(window.page_belle_sustainer.update_dico)

    QTimer.singleShot(100,window.showMaximized)

    # starts the individual processes only after the interface is built
    thread.start()
    server_conn.start()
    # the code stops here until app.exec() returns
    code = app.exec()

    # stop everything first, then join, like the tele server's _shutdown
    server_conn.stop()
    stop.set()                  # the radio receiver
    thread.join()
    logger_booster.stop()
    logger_sustainer.stop()
    server_conn.join()

    return code

if __name__ == "__main__":
    raise SystemExit(main())
