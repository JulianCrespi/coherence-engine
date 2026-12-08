"""Look up the employee behind a selected archive excerpt in the Relate startup store."""

import hashlib
from importlib import import_module
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
from threading import Lock

import relate


Startup = import_module("research.pilots.aster-harbor-pbc.agent_bootstrap").Startup
STORE_MEMBER = "aster-harbor-relate/aster-harbor-pbc.rl"
# The witness for each day fixes the speaker. An HTTP caller selects only a day.
DAY_AUTHORS = (
    "Teo", "Teo", "Bram", "Bram", "Bram",
    "Imani", "Imani", "Miro", "Jules", "Lian",
    "Imani", "Lian", "Inez", "Imani", "Sora",
    "Mina", "Jules", "Teo", "Imani", "Inez",
)
IDENTITY_FIELDS = ("day", "date", "owner", "owner_id", "agent_id", "role", "assignment_id", "team", "team_id")


class UnknownArchiveDay(ValueError):
    """The request must identify one of the twenty archive dates."""


class ArchiveRoster:
    def __init__(self, project_root):
        self.archive = Path(project_root) / "research/archive"
        self.temp = None
        self.lock = Lock()

    def _store_path(self):
        if self.temp is not None:
            return Path(self.temp.name) / "startup.rl"
        manifests = json.loads((self.archive / "archive-manifest.json").read_text())
        with tarfile.open(self.archive / "aster-harbor-archive.tar.gz") as package:
            member = package.getmember(STORE_MEMBER)
            if not member.isfile():
                raise ValueError("The packaged startup graph must be a file")
            with package.extractfile(member) as stream:
                payload = stream.read()
        if hashlib.sha256(payload).hexdigest() != manifests["files"][STORE_MEMBER]["sha256"]:
            raise ValueError("The packaged startup graph differs from its published hash")
        temp = TemporaryDirectory(prefix="coherence-archive-")
        store = Path(temp.name) / "startup.rl"
        try:
            store.write_bytes(payload)
        except OSError:
            temp.cleanup()
            raise
        self.temp = temp
        return store

    def population(self):
        with self.lock, relate.connect(str(self._store_path()), read_only=True) as graph:
            people = graph.execute("MATCH (e:Employee) RETURN count(e) AS total").single()["total"]
            agents = graph.execute("MATCH (a:EmployeeAgent) RETURN count(a) AS total").single()["total"]
        return {"people": people, "agents": agents}

    def read(self, day):
        if type(day) is not int or not 1 <= day <= len(DAY_AUTHORS):
            raise UnknownArchiveDay("Choose a business day from 1 through 20.")
        author = DAY_AUTHORS[day - 1]
        agent = "agent:aster-harbor:" + author.casefold()
        with self.lock, relate.connect(str(self._store_path()), read_only=True) as graph:
            identity = Startup(graph).restore(bound_agent_id=agent, simulation_day=day,
                                              session_id="archive-viewer")["identity"]
        if identity["owner"] != author or identity["agent_id"] != agent or identity["day"] != day:
            raise ValueError("The startup graph does not bind the selected author and day")
        return {key: identity[key] for key in IDENTITY_FIELDS}

    def close(self):
        with self.lock:
            if self.temp is not None:
                self.temp.cleanup()
                self.temp = None
