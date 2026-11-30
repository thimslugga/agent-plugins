# Configure YouCompleteMe
- [Quick setup for a reliable internet connection](#quick-setup)
- [Setup with limited connectivity, such as a cloud server in China or a local WSL environment](#setup-with-limited-connectivity)
- [Usage](#usage)
    - [Verify the installation](#verify-the-installation)
    - [Browse regular projects](#browse-regular-projects)
    - [Browse kernel source](#browse-kernel-source)
    - [Additional configuration](#additional-configuration)

## Quick setup
### Install dependencies
```
apt install build-essential cmake vim-nox python3-dev
```
### Download the plugin (assumes a Vim plugin manager is already enabled)
```
cd ~/.vim/bundle
git clone https://github.com/Valloric/YouCompleteMe.git
cd YouCompleteMe
git submodule update --init --recursive
```
### Build, install, and configure

Install only the C/C++ components.
```
cd ~/.vim/bundle/YouCompleteMe
python3 install.py --clangd-completer
```
Or install all components.
```
apt install mono-complete golang nodejs default-jdk npm
cd ~/.vim/bundle/YouCompleteMe
python3 install.py --all
```
## Setup with limited connectivity
### Install dependencies
```
apt install build-essential cmake vim-nox python3-dev
```
### Download the plugin (assumes a Vim plugin manager is already enabled)
Consider using a proxy for `git clone` and `git submodule update`. Many submodule dependencies are hosted by US providers other than GitHub, and the update may fail without a proxy.
```
cd ~/.vim/bundle
git clone https://github.com/Valloric/YouCompleteMe.git
cd YouCompleteMe
git submodule update --init --recursive
```
### Build the plugin
```
cd ~/.vim/bundle/YouCompleteMe
python3 install.py --clangd-completer
```
This step needs gcc-8. If CMake fails during configuration, set the CC and CXX versions before running it.
```
CC=gcc-8 CXX=g++-8 python3 install.py --clangd-completer
```
Without a proxy or with a slow proxy, this step may fail. The clangd archive is large, and Python's download may be interrupted.
```
vim ~/.vim/bundle/YouCompleteMe/third_party/ycmd/build.py
```
Open this file and find `DownloadClangd`.
```python
1100 def DownloadClangd( printer ):
1101   CLANGD_DIR = p.join( DIR_OF_THIRD_PARTY, 'clangd', )
1102   CLANGD_CACHE_DIR = p.join( CLANGD_DIR, 'cache' )
1103   CLANGD_OUTPUT_DIR = p.join( CLANGD_DIR, 'output' )
1104
1105   target = GetClangdTarget()
1106   target_name, check_sum = target[ not IS_64BIT ]
1107   target_name = target_name.format( version = CLANGD_VERSION )
1108   file_name = f'{ target_name }.tar.bz2'
1109   download_url = ( 'https://github.com/ycm-core/llvm/releases/download/'
1110                    f'{ CLANGD_VERSION }/{ file_name }' )
1111
1112   file_name = p.join( CLANGD_CACHE_DIR, file_name )
1113
1114   MakeCleanDirectory( CLANGD_OUTPUT_DIR )
1115
1116   if not p.exists( CLANGD_CACHE_DIR ):
1117     os.makedirs( CLANGD_CACHE_DIR )
1118   elif p.exists( file_name ) and not CheckFileIntegrity( file_name, check_sum ):
1119     printer( 'Cached Clangd archive does not match checksum. Removing...' )
1120     os.remove( file_name )
1121
1122   if p.exists( file_name ):
1123     printer( f'Using cached Clangd: { file_name }' )
1124   else:
1125     printer( f'[dude-debug] { file_name }' )
1126     printer( f"Downloading Clangd from { download_url }..." )
1127     DownloadFileTo( download_url, file_name )
1128     if not CheckFileIntegrity( file_name, check_sum ):
1129       raise InstallationFailed(
1130         'ERROR: downloaded Clangd archive does not match checksum.' )
1131
1132   printer( f"Extracting Clangd to { CLANGD_OUTPUT_DIR }..." )
1133   with tarfile.open( file_name ) as package_tar:
1134     package_tar.extractall( CLANGD_OUTPUT_DIR )
1135
1136   printer( "Done installing Clangd" )
```
Add a debug print at line 1125 and run it again.
```sh
/usr/bin/python3 ~/.vim/bundle/YouCompleteMe/third_party/ycmd/build.py --clangd-completer --verbose
```
Search the output for `dude-debug` to find the temporary location of `clangd-14.0.0-x86_64-unknown-linux-gnu.tar.bz2`. It should look like this.
```
~/.vim/bundle/YouCompleteMe/third_party/ycmd/third_party/clangd/cache/
```

Download the matching `clangd-14.0.0-x86_64-unknown-linux-gnu.tar.bz2` from the [clangd releases](https://github.com/ycm-core/llvm/releases) and put it in that location.

Run the installer again.
```
/usr/bin/python3 ~/.vim/bundle/YouCompleteMe/third_party/ycmd/build.py --clangd-completer --verbose
```
The installation succeeded if it prints `Done installing Clangd`.

## Usage
### Verify the installation
Open Vim and enter this in command mode.
```
:YcmDebugInfo
```
If Vim recognizes the command, the plugin is installed. If Vim cannot parse it, your .vimrc may contain conflicting settings.

Remove unnecessary commands from the vimrc and try again.

In my case, the conflict came from the `NERDTree` configuration.
```
" autocmd VimEnter * if argc() == 0 && !exists('s:std_in') | NERDTree | endif
```
Comment out this line.
### Browse regular projects
Install Bear to capture the compiler flags for each file when building with Make.
```sh
sudo apt install bear
```
Build the project with Bear as the command prefix. The project needs a makefile.
```sh
bear make
```
Specify the compiler with `CC=clang-12` if needed. See [Browse kernel source](#browse-kernel-source) for the reason.
```sh
bear make CC=clang-12
```
The build leaves `compile_commands.json` in the project directory. It records compiler options for each file.

YCM reads `compile_commands.json` to load the compiler options for a file such as `xxx.c`, enabling accurate navigation and syntax checking.

YCM looks for `compile_commands.json` automatically on initialization.

```py
211   # Return a compilation database object for the supplied path or None if no
212   # compilation database is found.
213   def LoadCompilationDatabase( self, file_dir ):
214     # We search up the directory hierarchy, to first see if we have a
215     # compilation database already for that path, or if a compile_commands.json
216     # file exists in that directory.
217     for folder in PathsToAllParentFolders( file_dir ):
218       # Try/catch to synchronise access to cache
219       try:
220         return self.compilation_database_dir_map[ folder ]
221       except KeyError:
222         pass
223
224       compile_commands = os.path.join( folder, 'compile_commands.json' )
225       if os.path.exists( compile_commands ):
226         database = ycm_core.CompilationDatabase( folder )
227
228         if database.DatabaseSuccessfullyLoaded():
229           self.compilation_database_dir_map[ folder ] = database
230           return database
231
232     # Nothing was found. No compilation flags are available.
233     # Note: we cache the fact that none was found for this folder to speed up
234     # subsequent searches.
235     self.compilation_database_dir_map[ file_dir ] = None
236     return None
```
The YCM file `third_party/ycmd/ycmd/completers/cpp/flags.py` defines the function that finds compile_commands.json. See its call sites for details.

### Browse kernel source
The kernel also needs `compile_commands.json` and provides `./scripts/clang-tools/gen_compile_commands.py` to generate it.

Build the kernel once before generating `compile_commands.json`. Install clang-12 first for this example, since older Clang versions lack the support needed to build this kernel.

```sh
sudo apt-get install clang-12 --install-suggests
```

Build the kernel with clang-12. This example builds arm64. If a required cross-compilation tool is missing, install it as needed.
```sh
cd /path/to/kernel/dir

make CC=clang-12 ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- menuconfig

make -j8 CC=clang-12 ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-
```

Generate `compile_commands.json`.

```sh
cd /path/to/kernel/dir

./scripts/clang-tools/gen_compile_commands.py
```

Syntax checking can speed up kernel development by surfacing compiler errors as you type.

### Additional configuration

If a 10,000-line file has syntax errors on three lines, use the location list to find them without paging through the file.

Add `let g:ycm_always_populate_location_list = 1` to .vimrc.

YCM then adds the line number of each error it finds to Vim's location_list.

Use `lnext` and `lprevious` to jump between errors.

The [official YCM documentation](https://github.com/ycm-core/YouCompleteMe#quick-feature-summary) covers the available options and how to use them.

Open a .c file from your project, including kernel source, to use syntax checking, completion, and symbol navigation.
