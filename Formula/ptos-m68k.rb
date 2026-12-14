require_relative "../lib/ptos_toolchain_formula"

class PtosM68k < Formula
  include PtosToolchainFormula

  desc "GCC, Binutils and C SDK for pTOS on m68k"
  homepage "https://github.com/kelihlodversson/pTOS-toolchain"
  revision 5

  bottle do
    root_url "https://github.com/kelihlodversson/pTOS-toolchain/releases/download/v1.0.6"
    sha256 cellar: "/opt/homebrew/Cellar", arm64_tahoe: "4f0bd0fc636207edc3b83bba5c8c5fb4218c6b860be658991b1906f55d746716"
  end

  def install
    install_ptos "m68k"
  end

  test do
    test_ptos "m68k"
  end
end
