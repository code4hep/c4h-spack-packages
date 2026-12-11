# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.builtin.build_systems.generic import Package

from spack.package import *


class C4hCommon(Package):
    """Commands for Code4hep development areas: c4hinit, c4henv, c4hbuild, c4htest."""

    homepage = "https://github.com/code4hep/c4h-common"
    git = "https://github.com/code4hep/c4h-common.git"

    version("main", branch="main")
    version("2026-12-11", commit="fec8b1dd3ba41013e325ce78cb33521e650c113b")
    version("2026-12-10", commit="cfb053c02d5a5180133c86a3e2b1415aa5ccdfbe")
    version("2026-12-09", commit="3a1daf3605d007ce4403cb85009f87fbd6a6fa2d")

    def install(self, spec, prefix):
        install_tree("bin", prefix.bin)
        install_tree("lib", prefix.lib)
        install("c4hset.sh", prefix)
        install("c4hset.csh", prefix)
