# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

# Extends the builtin recipe to provide the grpc-proto sources, which triton-client needs, and
# to allow building with C++20 and C++23.
import os

from spack_repo.builtin.packages.grpc.package import Grpc as BuiltinGrpc

from spack.package import *


class Grpc(BuiltinGrpc):
    # Replaces the builtin variant (values 11/14/17) to add C++20 and C++23. grpc 1.84.1 builds
    # with both against abseil-cpp cxxstd=17, with the same warnings as with C++17. The exported
    # CMake targets still require only cxx_std_17.
    variant(
        "cxxstd",
        default="11",
        values=("11", "14", "17", "20", "23"),
        multi=False,
        description="Use the specified C++ standard when building.",
    )

    # The GitHub release archives contain third_party/grpc-proto (a git submodule) as an empty
    # directory. grpc's CMakeLists.txt downloads it only if the directory does not exist, so
    # the configuration fails because of missing .proto files (also in 1.85.0). Provide the
    # sources as a resource, at the commit that grpc's CMakeLists.txt would download.
    # Spack does not place a resource into an existing directory, so it is staged next to it
    # and moved in place in patch().
    resource(
        name="grpc-proto",
        url="https://github.com/grpc/grpc-proto/archive/ec30f589e2519d595688b9a42f88a91bdd6b733f.tar.gz",
        sha256="5e9b520b22afbd53a662cc29017064be253c1dfa6df8958738594e7fec6ade33",
        destination="third_party",
        placement="grpc-proto-resource",
        when="@1.84.1",
    )

    def patch(self):
        super().patch()
        resource_dir = join_path("third_party", "grpc-proto-resource")
        if os.path.isdir(resource_dir):
            target = join_path("third_party", "grpc-proto")
            if os.path.isdir(target):
                os.rmdir(target)  # fails if not empty, i.e. if the archive already has it
            os.rename(resource_dir, target)
