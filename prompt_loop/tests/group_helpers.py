"""Write saved answers and the judge model's rows for them, linked by the answers file's hash."""

from __future__ import annotations

import hashlib
import json
from types import SimpleNamespace


def _save(runtime: SimpleNamespace) -> None:
    runtime.answers_path.write_text("".join(answer.model_dump_json() + "\n" for answer in runtime.answers))
    digest = hashlib.sha256(runtime.answers_path.read_bytes()).hexdigest()
    runtime.judge_path.write_text("".join(json.dumps(dict(row, artifact_sha256=digest,
                                                        answer_index=index)) + "\n"
                                         for index, row in enumerate(runtime.judges) if row is not None))
