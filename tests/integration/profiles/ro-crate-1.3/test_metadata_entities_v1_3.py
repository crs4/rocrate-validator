# Copyright (c) 2024-2026 CRS4
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import json
import logging

from rocrate_validator import models, services
from tests.ro_crates_v1_3 import MetadataEntities
from tests.shared import do_entity_test

logger = logging.getLogger(__name__)


__metadata_entities__ = MetadataEntities()


def test_valid_recommended_schema_type():
    """
    Test that the metadata document includes at least one Schema.org type.
    """
    do_entity_test(
        __metadata_entities__.valid_recommended_schema_type,
        models.Severity.RECOMMENDED,
        True,
        profile_identifier="ro-crate-1.3",
    )


def test_invalid_recommended_schema_type_warning():
    """
    Test that a warning is triggered when the metadata document
    does not include at least one Schema.org type.
    """
    do_entity_test(
        __metadata_entities__.invalid_recommended_schema_type,
        models.Severity.RECOMMENDED,
        False,
        profile_identifier="ro-crate-1.3",
        expected_triggered_requirements=["RO-Crate Metadata Entity: RECOMMENDED properties"],
        expected_triggered_issues=["RO-Crate Metadata Entity SHOULD include at least one Schema.org type"],
    )


def test_only_described_licenses_are_checked_for_recommended_properties():
    crate = __metadata_entities__.valid_recommended_schema_type
    metadata = json.loads((crate / "ro-crate-metadata.json").read_text(encoding="utf-8"))
    entities = {entity["@id"]: entity for entity in metadata["@graph"]}
    root = entities["./"]
    described = root["license"]["@id"]
    cited = "http://spdx.org/licenses/CC0-1.0"
    root["license"] = [root["license"], {"@id": cited}]
    metadata["@context"] = [metadata["@context"], {"alternateLicense": "https://schema.org/license"}]
    cited_via_https = "https://example.org/licenses/cited"
    root["alternateLicense"] = [{"@id": cited_via_https}, {"@id": "_:license"}]
    metadata["@graph"].append({"@id": "_:license", "@type": "CreativeWork", "name": "Custom license"})
    del entities[described]["name"]

    result = services.validate(
        models.ValidationSettings(
            rocrate_uri=models.URI(crate),
            profile_identifier="ro-crate-1.3",
            requirement_severity=models.Severity.RECOMMENDED,
            metadata_dict=metadata,
        )
    )

    assert not any(issue.violatingEntity in (cited, cited_via_https) for issue in result.issues)
    assert any(issue.message == "License entities SHOULD have a description" for issue in result.issues)
    assert any(
        issue.violatingEntity == described and issue.message == "License entities SHOULD have a name"
        for issue in result.issues
    )


def test_valid_recommended_entity_name():
    """
    Test that the metadata document includes a `name` property for at least one entity.
    """
    do_entity_test(
        __metadata_entities__.valid_recommended_name,
        models.Severity.RECOMMENDED,
        True,
        profile_identifier="ro-crate-1.3",
    )


def test_invalid_recommended_entity_name_warning():
    """
    Test that a warning is triggered when the metadata document
    does not include a `name` property for at least one entity.
    """
    do_entity_test(
        __metadata_entities__.invalid_recommended_name,
        models.Severity.RECOMMENDED,
        False,
        profile_identifier="ro-crate-1.3",
        expected_triggered_requirements=["RO-Crate Metadata Entity: RECOMMENDED properties"],
        expected_triggered_issues=["Entities SHOULD have a human-readable name"],
    )
