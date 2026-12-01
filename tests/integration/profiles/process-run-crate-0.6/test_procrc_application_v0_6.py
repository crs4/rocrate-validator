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

import logging

from rocrate_validator.models import Severity
from tests.ro_crates import InvalidProcRC_v0_6, ValidProcRC_v0_6
from tests.ro_crates_v1_3 import ContextualEntities
from tests.shared import SPARQL_PREFIXES, do_entity_test

# set up logging
logger = logging.getLogger(__name__)


def test_procrc_application_no_name():
    """
    Test a Process Run Crate where the application does not have a name.
    """
    do_entity_test(
        InvalidProcRC_v0_6().application_no_name,
        Severity.RECOMMENDED,
        False,
        ["ProcRC Application"],
        ["The Application SHOULD have a name"],
        profile_identifier="process-run-crate-0.6",
    )


def test_procrc_application_no_url():
    """
    Test a Process Run Crate where the application does not have a url.
    """
    do_entity_test(
        InvalidProcRC_v0_6().application_no_url,
        Severity.RECOMMENDED,
        False,
        ["ProcRC Application"],
        ["The Application SHOULD have a url"],
        profile_identifier="process-run-crate-0.6",
    )


def test_procrc_application_no_version():
    """
    Test a Process Run Crate where the application does not have a version or
    SoftwareVersion (SoftwareApplication).
    """
    do_entity_test(
        InvalidProcRC_v0_6().application_no_version,
        Severity.RECOMMENDED,
        False,
        ["ProcRC SoftwareApplication"],
        ["The SoftwareApplication SHOULD have a version or softwareVersion"],
        profile_identifier="process-run-crate-0.6",
    )


def test_procrc_application_version_softwareversion():
    """
    Test a Process Run Crate where the application has both a version and a
    SoftwareVersion (SoftwareApplication).
    """
    do_entity_test(
        InvalidProcRC_v0_6().application_version_softwareVersion,
        Severity.RECOMMENDED,
        False,
        ["ProcRC SoftwareApplication SingleVersion"],
        ["Process Run Crate SoftwareApplication should not have both version and softwareVersion"],
        profile_identifier="process-run-crate-0.6",
    )


def test_procrc_softwaresourcecode_no_version():
    """
    Test a Process Run Crate where the application does not have a version
    (SoftwareSourceCode).
    """
    do_entity_test(
        InvalidProcRC_v0_6().softwaresourcecode_no_version,
        Severity.RECOMMENDED,
        False,
        ["ProcRC SoftwareSourceCode or ComputationalWorkflow"],
        ["The SoftwareSourceCode or ComputationalWorkflow SHOULD have a version"],
        profile_identifier="process-run-crate-0.6",
    )


def test_procrc_application_id_no_absoluteuri():
    """
    Test a Process Run Crate where the id of the application is not an
    absolute URI.
    """
    do_entity_test(
        InvalidProcRC_v0_6().application_id_no_absoluteuri,
        Severity.RECOMMENDED,
        False,
        ["ProcRC SoftwareApplication ID"],
        ["The SoftwareApplication id SHOULD be an absolute URI"],
        profile_identifier="process-run-crate-0.6",
    )


def test_procrc_softwareapplication_no_softwarerequirements():
    """
    Test a Process Run Crate where the SoftwareApplication does not have a
    SoftwareRequirements.
    """
    do_entity_test(
        InvalidProcRC_v0_6().softwareapplication_no_softwarerequirements,
        Severity.OPTIONAL,
        False,
        ["ProcRC SoftwareApplication MAY"],
        ["The SoftwareApplication MAY have a softwareRequirements that points to a SoftwareApplication"],
        profile_identifier="process-run-crate-0.6",
    )


def test_procrc_softwareapplication_bad_softwarerequirements():
    """
    Test a Process Run Crate where the SoftwareApplication has a
    SoftwareRequirements that does not point to a SoftwareApplication.
    """
    do_entity_test(
        InvalidProcRC_v0_6().softwareapplication_bad_softwarerequirements,
        Severity.OPTIONAL,
        False,
        ["ProcRC SoftwareApplication MAY"],
        ["The SoftwareApplication MAY have a softwareRequirements that points to a SoftwareApplication"],
        profile_identifier="process-run-crate-0.6",
    )


def test_procrc_application_no_name_required_passes():
    """
    In Process Run Crate 0.6, SoftwareApplication name is only SHOULD, not MUST.
    """
    do_entity_test(
        ValidProcRC_v0_6().process_run_crate_v0_6,
        Severity.REQUIRED,
        True,
        profile_identifier="process-run-crate-0.6",
        rocrate_entity_mod_sparql=f"""
            {SPARQL_PREFIXES}
            DELETE {{ <https://www.imagemagick.org/> schema:name ?o }}
            WHERE {{ <https://www.imagemagick.org/> schema:name ?o }}
        """,
        metadata_only=True,
    )


def test_procrc_application_no_url_required_passes():
    """
    In Process Run Crate 0.6, SoftwareApplication url is only SHOULD, not MUST.
    """
    do_entity_test(
        ValidProcRC_v0_6().process_run_crate_v0_6,
        Severity.REQUIRED,
        True,
        profile_identifier="process-run-crate-0.6",
        rocrate_entity_mod_sparql=f"""
            {SPARQL_PREFIXES}
            DELETE {{ <https://www.imagemagick.org/> schema:url ?o }}
            WHERE {{ <https://www.imagemagick.org/> schema:url ?o }}
        """,
        metadata_only=True,
    )


def test_procrc_application_no_version_required_passes():
    """
    In Process Run Crate 0.6, SoftwareApplication version is only SHOULD, not MUST.
    """
    do_entity_test(
        ValidProcRC_v0_6().process_run_crate_v0_6,
        Severity.REQUIRED,
        True,
        profile_identifier="process-run-crate-0.6",
        rocrate_entity_mod_sparql=f"""
            {SPARQL_PREFIXES}
            DELETE {{ <https://www.imagemagick.org/> schema:version ?o }}
            WHERE {{ <https://www.imagemagick.org/> schema:version ?o }}
        """,
        metadata_only=True,
    )


def test_rocrate_1_3_software_application_still_required_after_procrc_load():
    """
    Deactivating SoftwareApplicationRequiredProperties in process-run-crate-0.6
    must not deactivate it when validating ro-crate-1.3 directly.
    """
    do_entity_test(
        ValidProcRC_v0_6().process_run_crate_v0_6,
        Severity.REQUIRED,
        True,
        profile_identifier="process-run-crate-0.6",
        rocrate_entity_mod_sparql=f"""
            {SPARQL_PREFIXES}
            DELETE {{ <https://www.imagemagick.org/> schema:name ?o }}
            WHERE {{ <https://www.imagemagick.org/> schema:name ?o }}
        """,
        metadata_only=True,
    )
    do_entity_test(
        ContextualEntities().invalid_software_application_no_name,
        Severity.REQUIRED,
        False,
        ["SoftwareApplication: REQUIRED `name`, `url`, `version`"],
        ["A SoftwareApplication MUST have a `name` property"],
        profile_identifier="ro-crate-1.3",
    )
