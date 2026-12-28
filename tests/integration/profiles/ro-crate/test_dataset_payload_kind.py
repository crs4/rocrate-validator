"""Attached Dataset identifiers must resolve to directories, not files."""

import json
from urllib.parse import unquote
from zipfile import ZipFile

import pytest

from rocrate_validator import models
from tests.shared import do_entity_test


@pytest.mark.parametrize("version", ["1.2", "1.3"])
@pytest.mark.parametrize("container", ["folder", "zip"])
@pytest.mark.parametrize(
    "identifier, entity_type, payload_kind, valid",
    [
        ("some_files.zip", "Dataset", "file", False),
        ("some%20files.zip", ["Dataset", "CreativeWork"], "file", False),
        ("directory", "Dataset", "directory", True),
        ("nested/data%20set/", ["Dataset", "CreativeWork"], "directory", True),
        ("data.txt", "File", "file", True),
        ("missing/", "Dataset", "missing", False),
    ],
)
def test_attached_dataset_payload_kind(*, tmp_path, version, container, identifier, entity_type, payload_kind, valid):
    crate = tmp_path / "crate"
    crate.mkdir()
    metadata = {
        "@context": f"https://w3id.org/ro/crate/{version}/context",
        "@graph": [
            {
                "@id": "ro-crate-metadata.json",
                "@type": "CreativeWork",
                "conformsTo": {"@id": f"https://w3id.org/ro/crate/{version}"},
                "about": {"@id": "./"},
            },
            {
                "@id": "./",
                "@type": "Dataset",
                "name": "Research dataset",
                "description": "Synthetic test data",
                "datePublished": "2026-01-01",
                "license": {"@id": "https://creativecommons.org/publicdomain/zero/1.0/"},
                "hasPart": [{"@id": identifier}],
            },
            {"@id": identifier, "@type": entity_type},
        ],
    }
    (crate / "ro-crate-metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
    payload = crate / unquote(identifier)
    if payload_kind == "directory":
        payload.mkdir(parents=True)
    elif payload_kind == "file":
        payload.parent.mkdir(parents=True, exist_ok=True)
        payload.write_text("Synthetic payload", encoding="utf-8")

    if container == "zip":
        archive = tmp_path / "crate.zip"
        with ZipFile(archive, "w") as zipped:
            for path in sorted(crate.rglob("*")):
                zipped.write(path, path.relative_to(crate).as_posix())
        crate = archive

    do_entity_test(
        crate,
        models.Severity.REQUIRED,
        valid,
        expected_triggered_requirements=[] if valid else ["Data Entity: REQUIRED resource availability"],
        expected_triggered_issues=[] if valid else [f"does not include the Data Entity '{identifier}'"],
        profile_identifier=f"ro-crate-{version}",
        skip_availability_check=True,
    )
