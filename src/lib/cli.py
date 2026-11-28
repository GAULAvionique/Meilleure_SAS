"""
The module that governs the CLI aspect of the SAS.
Mostly just made to clean up main.py's code.
"""

from argparse import ArgumentParser
from pathlib import Path
from collections.abc import Sequence

import logging
logger = logging.getLogger()
def configure_args(argv: Sequence[str]) -> ArgumentParser:
    """
    configures the parser and adds the arguments
    """
    parser = ArgumentParser(
        prog="./run.sh",
        description="Runs the GAUL SAS."
    )
    ## Logging
    # Log level
    log_levels = list(logging.getLevelNamesMapping().keys())
    parser.add_argument(
        "--log-level", "-L",
        type = str,
        default = "INFO",
        choices = log_levels,
        help =
        """
        Sets the log level. Only logs of the same level and higher are logged.
        Must be uppercase only.
        (Default: INFO)
        """
    )
    parser.add_argument(
        "--log-file",
        type = Path,
        help =
        """
        Sets the logging to be written to file instead of terminal.
        """
    )

    ## TelemetryServer
    # Address
    parser.add_argument(
        "--server-addr",
        type = str,
        default = "127.0.0.1",
        help =
        """
        Sets the address the SAS connects to.
        (Default: 127.0.0.1)
        """
    )
    # Port
    parser.add_argument(
        "--server-port",
        type = int,
        default = 42069, # so stupid, I love it
        help =
        """
        Sets the port the SAS connects to.
        (Default: 42069)
        """
    )
    return parser.parse_args(argv)
