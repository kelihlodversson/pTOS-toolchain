require_relative "../lib/ptos_toolchain_formula"

class PtosArm < Formula
  include PtosToolchainFormula

  desc "GCC, Binutils and C SDK for pTOS on ARM"
  homepage "https://github.com/kelihlodversson/pTOS-toolchain"
  revision 5

  bottle do
    root_url "https://github.com/kelihlodversson/pTOS-toolchain/releases/download/v1.0.6"
    sha256 cellar: "/opt/homebrew/Cellar", arm64_tahoe: "c8fc804597ff0f17aba33383219b9afa76b97571e6ff085788c460969720309f"
  end

  def install
    install_ptos "arm"
  end

  test do
    test_ptos "arm"
  end
end
