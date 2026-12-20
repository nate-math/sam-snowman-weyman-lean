"""Store run files in a private S3-compatible Garage bucket."""

import json
import os
from pathlib import Path, PurePosixPath

import boto3
from botocore.config import Config

from .runs import MANIFEST, read_manifest, run_path, sha256


class Garage:
    def __init__(self) -> None:
        self.bucket = os.environ["GARAGE_BUCKET"]
        self.client = boto3.client(
            "s3",
            endpoint_url=os.environ["GARAGE_ENDPOINT"],
            region_name=os.environ.get("GARAGE_REGION", "garage"),
            config=Config(
                s3={"addressing_style": "path"},
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )

    def publish(self, run_id: str) -> None:
        root = run_path(run_id)
        record = read_manifest(root)
        if record["status"] == "running":
            raise ValueError(f"run {run_id} has no final manifest")
        for output in record["outputs"]:
            relative = output_path(output["path"])
            path = root / relative
            if sha256(path) != output["sha256"]:
                raise ValueError(f"output changed since it was recorded: {relative}")
            self.client.upload_file(str(path), self.bucket, f"{run_id}/{relative}")
        self.client.upload_file(
            str(root / MANIFEST), self.bucket, f"{run_id}/{MANIFEST}"
        )

    def manifest(self, run_id: str) -> dict:
        run_path(run_id)
        response = self.client.get_object(
            Bucket=self.bucket, Key=f"{run_id}/{MANIFEST}"
        )
        with response["Body"] as stream:
            record = json.load(stream)
        if record["run_id"] != run_id:
            raise ValueError(f"manifest does not match run ID {run_id}")
        return record

    def fetch(self, run_id: str, destination: Path, filename: str | None = None) -> None:
        record = self.manifest(run_id)
        outputs = record["outputs"]
        if filename is not None:
            outputs = [output for output in outputs if output["path"] == filename]
            if not outputs and filename != MANIFEST:
                raise ValueError(f"{filename!r} is not an output of run {run_id}")

        destination.mkdir(parents=True, exist_ok=True)
        for output in outputs:
            relative = output_path(output["path"])
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + ".download")
            self.client.download_file(
                self.bucket, f"{run_id}/{relative}", str(temporary)
            )
            try:
                if sha256(temporary) != output["sha256"]:
                    raise ValueError(f"checksum mismatch: {relative}")
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)
        manifest_path = destination / MANIFEST
        manifest_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def output_path(value: str) -> PurePosixPath:
    path = PurePosixPath(value)
    if not path.parts or path.is_absolute() or ".." in path.parts or path.as_posix() != value:
        raise ValueError(f"invalid output path: {value!r}")
    return path
