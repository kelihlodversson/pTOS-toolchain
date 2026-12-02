# typed: true
# frozen_string_literal: true

# Shared implementation for the three formulae in this tap.
module PtosToolchainFormula
  def self.included(formula)
    formula.class_eval do
      url "https://github.com/kelihlodversson/pTOS-toolchain/archive/e1e89246d87f873dac0b28cf91839f44ea9ca8ac.tar.gz"
      version "16.2.0"
      sha256 "cbfd4cd47d01e216c1136679eb0a27b4953a305d4375a95518b24f573eddb019"
      license all_of: ["GPL-3.0-or-later", "LGPL-2.1-or-later"]

      depends_on "bison" => :build
      depends_on "m4" => :build
      depends_on "make" => :build
      depends_on "python@3.13" => :build
      depends_on "xz" => :build
      depends_on "flex"
      depends_on "gmp"
      depends_on "isl"
      depends_on "libmpc"
      depends_on "mpfr"
      depends_on "zstd"

      resource "gcc" do
        url "https://ftp.gnu.org/gnu/gcc/gcc-16.2.0/gcc-16.2.0.tar.xz"
        sha256 "e6738e29597f733270731aa90600f37ffdc045079dfc27ec7e8192cc81085c3e"
      end

      resource "binutils" do
        url "https://ftp.gnu.org/gnu/binutils/binutils-2.45.tar.xz"
        sha256 "c50c0e7f9cb188980e2cc97e4537626b1672441815587f1eab69d2a1bfbef5d2"
      end

      resource "pt-libc" do
        url "https://github.com/kelihlodversson/pt-libc/archive/17594286a95f4cacfa70c1c061dd7d8a25d81b4f.tar.gz"
        version "17594286a95f4cacfa70c1c061dd7d8a25d81b4f"
        sha256 "3b2a74d998f8423a602f73bffc09a3b96af2867ed7b93b84ae09e1545e6bd8e6"
      end

      resource "kconfiglib" do
        url "https://files.pythonhosted.org/packages/59/29/d557718c84ef1a8f275faa4caf8e353778121beefbe9fadfa0055ca99aae/kconfiglib-14.1.0.tar.gz"
        sha256 "bed2cc2216f538eca4255a83a4588d8823563cdd50114f86cf1a2674e602c93c"
      end
    end
  end

  def install_ptos(arch)
    work = buildpath/"work"
    downloads = work/"downloads"
    downloads.mkpath
    %w[gcc binutils].each do |name|
      source = resource(name)
      cp source.cached_download, downloads/File.basename(source.url)
    end
    resource("pt-libc").stage work/arch/"pt-libc-#{resource("pt-libc").version}"
    resource("kconfiglib").stage do
      (buildpath/"python-modules").install Dir["*.py"]
    end

    ENV["MAKE"] = Utils::Path.formula_opt_bin("make")/"gmake"
    ENV["JOBS"] = ENV.make_jobs.to_s
    ENV["PTOS_WORKDIR"] = work
    ENV["PTOS_CACHE"] = downloads
    ENV["PYTHONPATH"] = buildpath/"python-modules"
    # Versioned Python formulae keep the unversioned python3 command here.
    ENV.prepend_path "PATH", Utils::Path.formula_opt_libexec("python@3.13")/"bin"
    # Also work when Homebrew's superenv hides the brew executable.
    %w[gmp mpfr libmpc isl zstd].each do |name|
      ENV.append "CPPFLAGS", "-I#{Utils::Path.formula_opt_include(name)}"
      ENV.append "LDFLAGS", "-L#{Utils::Path.formula_opt_lib(name)}"
    end

    system "/bin/bash", "build.sh", arch, prefix,
           "--gcc", "16.2.0", "--binutils", "2.45"
    (pkgshare/"tests").install "tests/smoke.sh"
    (pkgshare/"tests").install "tests/m68k_auto_inc_dec.py",
                               "tests/m68k-auto-inc-dec.c",
                               "tests/m68k-auto-inc-dec-runtime.c",
                               "tests/m68k_reload_const_modes.py",
                               "tests/m68k-reload-const-modes.c",
                               "tests/m68k-reload-const-modes-runtime.c",
                               "tests/m68k_lra_address.py",
                               "tests/m68k-lra-address.c"
    # GCC and Binutils install common manuals. Keep them in a formula-specific
    # directory so the SDKs can be linked side by side.
    pkgshare.install info if info.exist?
    pkgshare.install man7 if man7.exist?
    # BFD discovers plugins by scanning the directory, so their basenames can
    # be target-specific without changing discovery or sharing a linked file.
    plugin = lib/"bfd-plugins/libdep.so"
    plugin.rename(plugin.dirname/"#{name}-libdep.so") if plugin.exist?
  end

  def test_ptos(arch)
    # brew test adds native macOS SDK include paths. Cross compilers must use
    # their target sysroot instead of those host headers and libraries.
    %w[CPATH C_INCLUDE_PATH CPLUS_INCLUDE_PATH OBJC_INCLUDE_PATH LIBRARY_PATH SDKROOT].each do |key|
      ENV.delete key
    end
    system "/bin/bash", pkgshare/"tests/smoke.sh", prefix, arch
  end
end
