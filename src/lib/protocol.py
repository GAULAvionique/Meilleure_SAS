"""
The module for the management of data across the process.
It translates python objects into json and json into python objects.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from .errors import SASError

_SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schemas" / "protocol.json"
_SCHEMA = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
_REGISTRY = Registry().with_resources([(_SCHEMA["$id"], Resource.from_contents(_SCHEMA))])

PROTOCOL_VERSION: int = _SCHEMA["$defs"]["hello"]["properties"]["protocol"]["const"]

def validator_for(name: str) -> Draft202012Validator:
    """
    returns a json validator for one of the definitions inside the schema ("$defs" fields)
    """
    return Draft202012Validator({"$ref": f"{_SCHEMA['$id']}#/$defs/{name}"}, registry=_REGISTRY)

_SERVER_MESSAGES = {
    "hello":   validator_for("hello"),
    "samples": validator_for("samples"),
    "error":   validator_for("error"),
}


class ProtocolError(SASError):
    """
    The client received something that just don't work.
    Code 76 represents EX_PROTOCOL in sysexits.h
    """
    # In truth, the error will likely never reach main
    # because it will probably be handled by the thread
    # Typo is intentional, btw
    exit_code = 76

class ProtocolVersionError(ProtocolError):
    """
    The server speaks a protocol that the SAS does not. Meaning reconnecting will
    not fix the issue.
    """
    # This one will likely force the process to exit
    # TODO though it remains open-ended, depending on the mood

@dataclass(frozen=True, slots=True)
class Data:
    """
    A single point in time's worth of data.
    """
    n: int
    t_ms: int
    stage: str | None
    values: dict[str, float | bool | str] | None

@dataclass(frozen=True, slots=True)
class Hello:
    """
    Dataclass for hellos
    """
    protocol: int
    session: str
    fields: dict[str, str | None]

@dataclass(frozen=True, slots=True)
class Error:
    """
    dataclass for errors
    """
    code: str
    detail: str

def decode(line: bytes) -> Hello | list[Data] | Error:
    """
    One line from the server, checked against the schema. Raises ProtocolError if invalid.
    """
    try:
        message = json.loads(line)
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ProtocolError(f"not valid JSON: {e}") from e

    # attempts to get a working validator for the type in the json
    msg_type = message.get("type") if isinstance(message, dict) else None
    validator = _SERVER_MESSAGES.get(msg_type)
    if validator is None:
        raise ProtocolError(f"Unknown message type: {msg_type!r}")

    errors = [f"{e.json_path}: {e.message}" for e in validator.iter_errors(message)]
    if errors:
        raise ProtocolError("; ".join(errors))

    match message["type"]:
        case "hello":
            return Hello(message["protocol"], message["session"], message["fields"])
        case "samples":
            return [Data(**entry) for entry in message["data"]]
        case "error":
            return Error(message["code"], message["detail"])
        case _:
            raise ProtocolError(f"unhandled type {message['type']}")


def _encode(message:dict) -> bytes:
    """
    Encodes python objects into valid json.
    """
    return json.dumps(message, separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"

def encode_get(from_n: int, to_n: int) -> bytes:
    """
    Encodes a get request into json.
    """
    return _encode({"type": "get", "from_n": from_n, "to_n": to_n})
