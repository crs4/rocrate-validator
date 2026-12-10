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

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import TYPE_CHECKING

from rocrate_validator.errors import ROCrateInvalidURIError
from rocrate_validator.utils import log as logging
from rocrate_validator.utils.http import HTTPRangeReader, HttpRequester

from .base import ROCrate
from .metadata import ROCrateMetadata
from .package_type import PackageType

if TYPE_CHECKING:
    from rocrate_validator.utils.uri import URI

# set up logging
logger = logging.getLogger(__name__)


class ROCrateInMemory(ROCrate):
    """Metadata without an implicit payload directory or working-directory root."""

    def __init__(self, uri: str = "urn:rocrate-validator:in-memory/"):
        super().__init__(uri)

    @property
    def is_in_memory(self) -> bool:
        return True

    @property
    def size(self) -> int:
        return self.metadata.size

    def list_files(self) -> list[Path]:
        return []

    def has_descriptor(self) -> bool:
        return True

    def has_file(self, path: Path) -> bool:
        return False

    def has_directory(self, path: Path) -> bool:
        return False

    def get_file_size(self, path: Path) -> int:
        raise NotImplementedError("In-memory metadata has no payload storage")

    def get_file_content(self, path: Path, binary_mode: bool = True) -> str | bytes:
        raise NotImplementedError("In-memory metadata has no payload storage")


class ROCrateLocalFolder(ROCrate):
    """
    Class representing an RO-Crate stored in a local folder.
    """

    def __init__(self, path: str | Path | URI, relative_root_path: str | Path | None = None):
        super().__init__(path, relative_root_path=relative_root_path)

        # cache the list of files
        self._files = None
        self._metadata_descriptor_id: str | None = None

        # check if the path is a directory
        if not self.has_directory(self.uri.as_path()):
            raise ROCrateInvalidURIError(uri=path)

    @property
    def size(self) -> int:
        return sum(f.stat().st_size for f in self.list_files() if f.is_file())

    @property
    def metadata_descriptor_id(self) -> str:
        if self._metadata_descriptor_id:
            return self._metadata_descriptor_id
        base_path = self.uri.as_path()
        canonical = self.attached_descriptor_id
        if (base_path / canonical).is_file():
            self._metadata_descriptor_id = canonical
            return canonical
        candidates = sorted(
            (p for p in base_path.rglob(f"*{ROCrateMetadata.METADATA_FILE_DESCRIPTOR}") if p.is_file()),
            key=lambda p: (len(p.relative_to(base_path).parts), str(p)),
        )
        if len(candidates) != 1:
            self._metadata_descriptor_id = canonical
            return self._metadata_descriptor_id
        self._metadata_descriptor_id = candidates[0].relative_to(base_path).as_posix()
        return self._metadata_descriptor_id

    def resolve_payload_path(self, path: Path) -> Path:
        return (self.relative_root_path or Path()) / path

    def list_files(self) -> list[Path]:
        if not self._files:
            self._files = []
            base_path = self.uri.as_path()
            for file in base_path.rglob("*"):
                if file.is_file():
                    self._files.append(base_path / file)
        return self._files

    def get_file_size(self, path: Path) -> int:
        path = self.__parse_path__(path)
        if not self.has_file(path):
            raise FileNotFoundError(f"File not found: {path}")
        return path.stat().st_size

    def get_file_content(self, path: Path, binary_mode: bool = True) -> str | bytes:
        path = self.__parse_path__(path)
        if not self.has_file(path):
            raise FileNotFoundError(f"File not found: {path}")
        return path.read_bytes() if binary_mode else path.read_text(encoding="utf-8")


class ROCrateLocalZip(ROCrate):
    def __init__(
        self,
        path: str | Path | URI,
        relative_root_path: str | Path | None = None,
        init_zip: bool = True,
    ):
        super().__init__(path, relative_root_path=relative_root_path)

        # initialize the zip reference
        self._zipref: zipfile.ZipFile | None = None
        if init_zip:
            self.__init_zip_reference__()

        # cache the list of files
        self._files = None
        self._metadata_descriptor_id: str | None = None

    def __del__(self):
        try:
            if self._zipref and self._zipref.fp is not None:
                self._zipref.close()
                del self._zipref
        except Exception:
            if logger.isEnabledFor(logging.DEBUG):
                logger.exception("Error closing zip reference")

    def __parse_path__(self, path):
        assert path, "Path cannot be None"
        return path

    def resolve_payload_path(self, path: Path) -> Path:
        # A metadata-relative path can begin with the same segments as its enclosing ZIP root.
        return (self.relative_root_path or Path()) / path

    @property
    def size(self) -> int:
        return self.uri.as_path().stat().st_size

    def __init_zip_reference__(self):
        path = self.uri.as_path()
        # check if the path is a file
        if not self.uri.as_path().is_file():
            raise ROCrateInvalidURIError(uri=path)
        # check if the file is a zip file
        if self.uri.as_path().suffix != ".zip":
            raise ROCrateInvalidURIError(uri=path)
        self._zipref = zipfile.ZipFile(path)  # pylint: disable=consider-using-with
        logger.debug("Initialized zip reference: %s", self._zipref)

    @staticmethod
    def _zip_member_name(path: str | Path) -> str:
        # ZIP member names are slash-delimited on all host platforms.
        return path.as_posix() if isinstance(path, Path) else path.replace("\\", "/")

    def __get_file_info__(self, path: str | Path) -> zipfile.ZipInfo:
        assert self._zipref is not None, "Zip reference not initialized"
        try:
            return self._zipref.getinfo(self._zip_member_name(path))
        except KeyError:
            logger.error("File not found in zip: %s", path)
            raise FileNotFoundError(f"File not found in zip: {path}") from None

    def has_descriptor(self) -> bool:
        """
        Check if the RO-Crate has a metadata descriptor file.
        :rtype: bool
        """
        path = self.__parse_path__(Path(self.metadata_descriptor_id))
        return str(path) in [str(_) for _ in self.list_files()]

    @property
    def metadata_descriptor_id(self) -> str:
        if self._metadata_descriptor_id:
            return self._metadata_descriptor_id
        canonical = self.attached_descriptor_id
        if Path(canonical) in self.list_files():
            self._metadata_descriptor_id = canonical
            return canonical
        candidates = sorted(
            (p for p in self.list_files() if str(p).endswith(ROCrateMetadata.METADATA_FILE_DESCRIPTOR)),
            key=lambda p: (len(p.parts), str(p)),
        )
        if len(candidates) != 1:
            self._metadata_descriptor_id = canonical
            return self._metadata_descriptor_id
        self._metadata_descriptor_id = candidates[0].as_posix()
        return self._metadata_descriptor_id

    def has_file(self, path: Path) -> bool:
        path = self.__parse_path__(path)
        name = self._zip_member_name(path)
        for p in self.list_files():
            if name == p.as_posix():
                info = self.__get_file_info__(path)
                return not info.is_dir()
        return False

    def has_directory(self, path: Path) -> bool:
        assert path, "Path cannot be None"
        assert self._zipref is not None, "Zip reference not initialized"
        for candidate in (path, self.__parse_path__(path)):
            name = self._zip_member_name(candidate)
            for p in self._zipref.namelist():
                if p in (name, f"{name}/"):
                    info = self.__get_file_info__(p)
                    return info.is_dir()
        return False

    def list_files(self) -> list[Path]:
        if not self._files:
            assert self._zipref is not None, "Zip reference not initialized"
            self._files = []
            for file in self._zipref.namelist():
                self._files.append(Path(file))
        return self._files

    def list_entries(self) -> list[zipfile.ZipInfo]:
        assert self._zipref is not None, "Zip reference not initialized"
        return self._zipref.infolist()

    def get_entry(self, path: Path) -> zipfile.ZipInfo:
        """
        Return the ZipInfo object for the specified path.
        """
        return self.__get_file_info__(self.__parse_path__(path))

    def get_file_size(self, path: Path) -> int:
        assert self._zipref is not None, "Zip reference not initialized"
        return self._zipref.getinfo(self._zip_member_name(self.__parse_path__(path))).file_size

    def get_file_content(self, path: Path, binary_mode: bool = True) -> str | bytes:
        path = self.__parse_path__(path)
        if not self.has_file(path):
            raise FileNotFoundError(f"File not found: {path}")
        assert self._zipref is not None, "Zip reference not initialized"
        data = self._zipref.read(self._zip_member_name(path))
        return data if binary_mode else data.decode("utf-8")


class ROCrateLocalMetadataFile(ROCrate):
    def __init__(self, path: str | Path | URI, relative_root_path: str | Path | None = None):
        super().__init__(path, relative_root_path=relative_root_path)

        if not self.uri.is_local_file():
            raise ROCrateInvalidURIError(uri=path)

        suffix = self.uri.as_path().suffix.lower()
        if suffix not in (".json", ".jsonld"):
            raise ROCrateInvalidURIError(uri=path, message="Unsupported metadata file format")

    @property
    def package_type(self) -> PackageType:
        return getattr(self, "_package_type", PackageType.DETACHED)

    @property
    def metadata_descriptor_id(self) -> str:
        return self.uri.as_path().name

    @property
    def size(self) -> int:
        return self.uri.as_path().stat().st_size

    def list_files(self) -> list[Path]:
        return [Path(self.metadata_descriptor_id)]

    def has_descriptor(self) -> bool:
        return True

    def has_file(self, path: Path) -> bool:
        return path.name == self.metadata_descriptor_id

    def get_file_size(self, path: Path) -> int:
        if path.name != self.metadata_descriptor_id:
            raise FileNotFoundError(f"File not found: {path}")
        return self.uri.as_path().stat().st_size

    def get_file_content(self, path: Path, binary_mode: bool = True) -> str | bytes:
        if path.name != self.metadata_descriptor_id:
            raise FileNotFoundError(f"File not found: {path}")
        return self.uri.as_path().read_bytes() if binary_mode else self.uri.as_path().read_text(encoding="utf-8")


class ROCrateRemoteMetadataFile(ROCrate):
    def __init__(self, uri: str | Path | URI, relative_root_path: str | Path | None = None):
        super().__init__(uri, relative_root_path=relative_root_path)

        if not self.uri.is_remote_resource():
            raise ROCrateInvalidURIError(uri=uri)

    @property
    def package_type(self) -> PackageType:
        return getattr(self, "_package_type", PackageType.DETACHED)

    @property
    def metadata_descriptor_id(self) -> str:
        return Path(self.uri.get_path()).name

    @property
    def size(self) -> int:
        response = HttpRequester().head(str(self.uri))
        response.raise_for_status()
        file_size = response.headers.get("Content-Length")
        if file_size is None:
            raise ValueError("Could not determine the file size from the headers")
        return int(file_size)

    def list_files(self) -> list[Path]:
        return [Path(self.metadata_descriptor_id)]

    def has_descriptor(self) -> bool:
        return True

    def has_file(self, path: Path) -> bool:
        return path.name == self.metadata_descriptor_id

    def get_file_size(self, path: Path) -> int:
        if path.name != self.metadata_descriptor_id:
            raise FileNotFoundError(f"File not found: {path}")
        return self.size

    def get_file_content(self, path: Path, binary_mode: bool = True) -> str | bytes:
        if path.name != self.metadata_descriptor_id:
            raise FileNotFoundError(f"File not found: {path}")
        response = HttpRequester().get(str(self.uri), headers={"Accept": "application/ld+json"})
        response.raise_for_status()
        return response.content if binary_mode else response.text


class ROCrateRemoteZip(ROCrateLocalZip):
    def __init__(self, path: str | Path | URI, relative_root_path: str | Path | None = None):
        super().__init__(path, relative_root_path=relative_root_path, init_zip=False)

        # # initialize the zip reference
        self.__init_zip_reference__()

    def __init_zip_reference__(self):
        url = str(self.uri)

        # check if the URI is available
        if not self.uri.is_available():
            raise ROCrateInvalidURIError(uri=url, message="URI is not available")

        # Let zipfile handle directory offsets, comments and entry reads while
        # translating its seeks into absolute HTTP ranges (never suffix ranges).
        try:
            self._zipref = zipfile.ZipFile(  # pylint: disable=consider-using-with
                HTTPRangeReader(url, self.size)
            )
        except zipfile.BadZipFile as exc:
            # zipfile masks OSError (including requests' HTTPError) while reading
            # the directory. Preserve transport errors instead of reporting a bad ZIP.
            if isinstance(exc.__context__, OSError):
                raise exc.__context__ from None
            raise

    @property
    def size(self) -> int:
        response = HttpRequester().head(str(self.uri), allow_redirects=True, headers={"Accept-Encoding": "identity"})
        response.raise_for_status()  # Check if the request was successful
        file_size = response.headers.get("Content-Length")
        if file_size is not None:
            return int(file_size)
        raise ValueError("Could not determine the file size from the headers")
