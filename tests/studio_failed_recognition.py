"""Seed one genuinely failed recognition stage in the browser runner's isolated store."""
import os
from pathlib import Path
import sys

from engine import transcript
from engine.stages import Store
from studio.store import database, root


def fail(report):
    raise ValueError("Saved fixture: this audio chunk could not be recognised")


def seed(project):
    sandbox = Path(os.environ["CLIPR_TEST_SANDBOX"]).resolve()
    if root()!=sandbox/"studio" or Path(os.environ["CLIPR_STATE_DIR"]).resolve()!=sandbox/"state":
        raise ValueError("Recognition fixtures require the isolated browser sandbox")
    model = sandbox/"recognition-fixture"
    model.mkdir(exist_ok=True)
    (model/"model.bin").touch()    # No inference is performed. Both chunks below have terminal stage states.
    with database() as db:
        item = db.execute("SELECT source,duration FROM projects WHERE id=?",(project,)).fetchone()
    if item["duration"]!=60:
        raise ValueError("Expected the generated 60-second asset")
    source = root()/"assets"/project/item["source"]
    digest = transcript.file_sha(source)
    settings = dict(version=transcript.VERSION,model=transcript.model_identity(model),language="en")
    name = "seed-sandbox-recognition-in-"+project
    with Store() as store:
        quiet, = store.declare(name,[dict(source=digest,kind="silence",settings=transcript.SILENCE)])
        store.execute(name,quiet,lambda report:[])
        first,last = store.declare(name,[dict(source=digest,kind="transcript-chunk",settings=settings,span=span,needs=[quiet])
                                         for span in ((0.0,30.0),(30.0,60.0))])
        rows = [dict(start=n*5,end=n*5+4.5,text=f"Recorded sentence {n} ends here.") for n in range(6)]
        store.execute(name,first,lambda report:dict(span=[0,30],language="en",probability=1.0,segments=rows,outsideChunk=0))
        for _ in range(3):
            store.execute(name,last,fail)


if __name__=="__main__":
    seed(sys.argv[1])
