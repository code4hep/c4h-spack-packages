# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

import os

from spack_repo.builtin.build_systems.cmake import CMakePackage

from spack.package import *


class TritonClient(CMakePackage):
    """C++ and Python gRPC client libraries of the Triton Inference Server.

    The recipe follows the CMS build (cmsdist triton-inference-client.spec)."""

    homepage = "https://github.com/triton-inference-server/client"
    git = "https://github.com/triton-inference-server/client.git"

    maintainers("makortel")

    license("BSD-3-Clause", checked_by="makortel")

    # Same commits as CMS (branch r22.08)
    version("2.25.0", commit="b4f10a4650a6c3acd0065f063fd1b9c258f10b73")

    common_commit = "d5c561841e9bd0818c40e5153bdb88e98725ee79"
    resource(
        name="common",
        git="https://github.com/triton-inference-server/common.git",
        commit=common_commit,
        destination=".",
        placement="common",
        when="@2.25.0",
    )

    variant(
        "cxxstd",
        default="20",
        values=("17", "20", "23"),
        multi=False,
        description="C++ standard to use",
    )

    # GPU (CUDA shared memory) support is disabled for now (TRITON_ENABLE_GPU=OFF).
    # A cuda variant will be added later.

    depends_on("c", type="build")
    depends_on("cxx", type="build")
    depends_on("cmake@3.18:", type="build")

    extends("python")

    # The dependency versions are pinned to the combination that has been tested.

    depends_on("protobuf@32.1")
    depends_on("rapidjson@1.2.0-2024-08-16")
    depends_on("re2+shared+pic")

    # C++ standards of abseil-cpp and grpc:
    # - CMS builds abseil-cpp, protobuf and grpc with its own C++ standard (C++20).
    # - In Spack, protobuf@32.1: and py-grpcio@1.71: force abseil-cpp cxxstd=17. Keep abseil-cpp
    #   pinned to cxxstd=17 until the builtin recipes allow 20.
    # - grpc (our recipe, which adds C++20 and C++23) is built with the same standard as the
    #   client (cxxstd variant).
    # - Building grpc and the client with C++20 or C++23 on top of abseil-cpp built with C++17 is
    #   fine as long as abseil-cpp is built with C++17 or later, so that absl::string_view /
    #   absl::optional are the std:: types and the ABI matches.
    depends_on("abseil-cpp@20260107.1 +shared cxxstd=17")
    depends_on("grpc@1.84.1 +shared")
    for _std in ("17", "20", "23"):
        depends_on(f"grpc cxxstd={_std}", when=f"cxxstd={_std}")
    del _std

    depends_on("py-protobuf@6.32.1", type=("build", "run"))
    depends_on("py-grpcio@1.81.1", type=("build", "run"))
    depends_on("py-grpcio-tools@1.81.1", type=("build", "run"))
    depends_on("py-numpy@2.5.4", type=("build", "run"))
    depends_on("py-python-rapidjson@1.10", type=("build", "run"))
    depends_on("py-setuptools", type="build")
    depends_on("py-wheel", type="build")

    root_cmakelists_dir = "src/c++"

    # Note for consumers: the installed TritonClientConfig.cmake does not call find_dependency()
    # for any of its dependencies. Before find_package(TritonClient), consumers must call
    #   find_package(gRPC)          # also finds Protobuf, in CONFIG mode
    #   find_package(TritonCommon)  # TritonClient::grpcclient refers to its targets
    # Do not call find_package(Protobuf) in module mode before find_package(gRPC): the
    # targets of CMake's FindProtobuf then clash with the protobuf CONFIG package loaded by gRPC.
    # The interface of TritonClient::grpcclient does not include gRPC (only protobuf and
    # Threads), so consumers that include grpc_client.h must also link gRPC::grpc++ to get the
    # gRPC headers. Using the functions declared in triton/common/model_config.h requires
    # linking TritonCommon::triton-common-model-config.

    def patch(self):
        # build shared libraries of the common repository, as in cmsdist
        filter_file(
            r"^(project\(.*)$",
            # a real newline: filter_file does not expand escape sequences other than \1, \2, ...
            "\\1\n" 'option(BUILD_SHARED_LIBS "Build using shared libraries" ON)',
            join_path("common", "CMakeLists.txt"),
        )
        build_wheel = join_path("src", "python", "library", "build_wheel.py")
        filter_file(r"^import os$", "import os,sys", build_wheel)
        # distutils was removed in Python 3.12; use shutil.copytree instead (not in cmsdist)
        filter_file(
            r"^from distutils.dir_util import copy_tree$", "from shutil import copytree", build_wheel
        )
        filter_file(
            "copy_tree(src, dest, preserve_symlinks=1)",
            "copytree(src, dest, symlinks=True, dirs_exist_ok=True)",
            build_wheel,
            string=True,
        )

    def _common_args(self):
        return [
            self.define("CMAKE_INSTALL_LIBDIR", "lib"),
            self.define("CMAKE_CXX_STANDARD", self.spec.variants["cxxstd"].value),
            self.define("CMAKE_CXX_STANDARD_REQUIRED", True),
            self.define("TRITON_ENABLE_PERF_ANALYZER", False),
            self.define("TRITON_ENABLE_EXAMPLES", False),
            self.define("TRITON_ENABLE_TESTS", False),
            self.define("TRITON_ENABLE_GPU", False),
            self.define("TRITON_COMMON_REPO_TAG", self.common_commit),
            self.define(
                "FETCHCONTENT_SOURCE_DIR_REPO-COMMON", join_path(self.stage.source_path, "common")
            ),
            self.define("FETCHCONTENT_FULLY_DISCONNECTED", True),
        ]

    def cmake_args(self):
        return self._common_args() + [
            self.define("TRITON_ENABLE_CC_HTTP", False),
            self.define("TRITON_ENABLE_CC_GRPC", True),
            self.define("TRITON_USE_THIRD_PARTY", False),
            self.define("TRITON_KEEP_TYPEINFO", True),
            self.define("CMAKE_CXX_FLAGS", "-Wno-error -Wno-error=deprecated-declarations"),
        ]

    @run_after("install")
    def install_python_client(self):
        build_dir = join_path(self.stage.path, "spack-build-python")
        mkdirp(build_dir)
        args = self.std_cmake_args + self._common_args() + [
            self.define("TRITON_ENABLE_PYTHON_HTTP", False),
            self.define("TRITON_ENABLE_PYTHON_GRPC", True),
            self.define("TRITON_VERSION", str(self.spec.version)),
            self.define(
                "CMAKE_CXX_FLAGS",
                "-Wno-error -Wno-error=cpp -Wno-error=sign-compare "
                "-Wno-error=deprecated-declarations",
            ),
        ]
        with working_dir(build_dir):
            cmake(join_path(self.stage.source_path, "src", "python"), *args)
            make()
            install_tree(join_path("library", "linux", "wheel", "build", "lib"), python_purelib)

    @run_after("install")
    def remove_unneeded(self):
        os.remove(join_path(self.prefix.include, "triton", "common", "triton_json.h"))
