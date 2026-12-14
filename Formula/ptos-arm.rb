require_relative "../lib/ptos_toolchain_formula"

class PtosArm < Formula
  include PtosToolchainFormula

  desc "GCC, Binutils and C SDK for pTOS on ARM"
  homepage "https://github.com/kelihlodversson/pTOS-toolchain"
  revision 5

  bottle do
    root_url "https://github.com/kelihlodversson/pTOS-toolchain/releases/download/v1.0.5"
    sha256 cellar: "/opt/homebrew/Cellar", arm64_tahoe: "fae83991604c90c6d6c1b616994593b8d97db8492a9d66dc452f7a17be0a8136"
  end

  def install
    install_ptos "arm"
  end

  test do
    test_ptos "arm"
  end
end
