require_relative "../lib/ptos_toolchain_formula"

class PtosArm < Formula
  include PtosToolchainFormula

  desc "GCC, Binutils and C SDK for pTOS on ARM"
  homepage "https://github.com/kelihlodversson/pTOS-toolchain"
  revision 4

  bottle do
    root_url "https://github.com/kelihlodversson/pTOS-toolchain/releases/download/v1.0.4"
    sha256 cellar: "/opt/homebrew/Cellar", arm64_tahoe: "c88ca0eaa5ce0b3685a376f1c2bb7b8b917922869b79560104b9882617c0f25e"
  end

  def install
    install_ptos "arm"
  end

  test do
    test_ptos "arm"
  end
end
