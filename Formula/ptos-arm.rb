require_relative "../lib/ptos_toolchain_formula"

class PtosArm < Formula
  include PtosToolchainFormula

  desc "GCC, Binutils and C SDK for pTOS on ARM"
  homepage "https://github.com/kelihlodversson/pTOS-toolchain"
  revision 6

  bottle do
    root_url "https://github.com/kelihlodversson/pTOS-toolchain/releases/download/v1.0.7"
    sha256 cellar: "/opt/homebrew/Cellar", arm64_tahoe: "bdf415ed93e85714d4aae9c0fe919691e7af8adbd3b9adeeadce62801fd516a4"
  end

  def install
    install_ptos "arm"
  end

  test do
    test_ptos "arm"
  end
end
