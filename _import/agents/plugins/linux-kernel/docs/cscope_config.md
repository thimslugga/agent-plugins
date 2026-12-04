# A minimal terminal setup for browsing code

## Recommended setup
1. Configure a terminal proxy so tools such as curl and git clone can reach the resources they need.
2. Switch your shell to zsh.
3. Enable copying with the left mouse button.

## Configure Vim
Add the following to ~/.vimrc.
```vim
set number
set hlsearch
set statusline+=%f
set laststatus=2
set paste

set listchars=tab:>-,trail:-,extends:#,nbsp:-
set list

set noexpandtab
set tabstop=8
"-------------------setting for pathogen------------------
execute pathogen#infect()
syntax on
filetype plugin indent on

"-------------------setting for kernel format-------------
" 80 characters line
set colorcolumn=101
"execute "set colorcolumn=" . join(range(81,335), ',')
highlight ColorColumn ctermbg=Black ctermfg=DarkRed

" Highlight trailing spaces
" http://vim.wikia.com/wiki/Highlight_unwanted_spaces
highlight ExtraWhitespace ctermbg=red guibg=red
match ExtraWhitespace /\s\+$/
autocmd BufWinEnter * match ExtraWhitespace /\s\+$/
autocmd InsertEnter * match ExtraWhitespace /\s\+\%#\@<!$/
autocmd InsertLeave * match ExtraWhitespace /\s\+$/
autocmd BufWinLeave * call clearmatches()

"-------------------setting for NERDTree-------------
nnoremap <F2> :NERDTreeToggle<CR>
" Start NERDTree when Vim is started without file arguments.
autocmd StdinReadPre * let s:std_in=1
autocmd VimEnter * if argc() == 0 && !exists('s:std_in') | NERDTree | endif

" Close the tab if NERDTree is the only window remaining in it.
autocmd BufEnter * if winnr('$') == 1 && exists('b:NERDTree') && b:NERDTree.isTabTree() | quit | endif

"-------------------setting for row-column highlight------------
set cursorcolumn
set cursorline

highlight CursorLine   cterm=NONE ctermbg=black ctermfg=NONE guibg=NONE guifg=NONE
highlight CursorColumn cterm=NONE ctermbg=black ctermfg=NONE guibg=NONE guifg=NONE
```
The comments explain what each setting does.

## Install the Pathogen plugin manager for Vim
[Introduction to Pathogen](https://github.com/tpope/vim-pathogen)

Run this command in the terminal.
```sh
mkdir -p ~/.vim/autoload ~/.vim/bundle && \
curl -LSso ~/.vim/autoload/pathogen.vim https://tpo.pe/pathogen.vim
```
Add these lines to `.vimrc` so Vim starts Pathogen and loads the plugins when it opens a file. The configuration above already includes them.
```
execute pathogen#infect()
syntax on
filetype plugin indent on
```

## Install cscope maps
Vim supports cscope by default. A command such as `:cs f g __schedule` finds a specific symbol. cscope maps provides shortcuts for these lookups and searches parent directories for the nearest cscope database for the current file.

[Introduction to cscope maps](https://github.com/joe-skb7/cscope-maps.git)

Run this in the terminal.
```sh
cd ~/.vim/bundle
$ git clone https://github.com/joe-skb7/cscope-maps.git ~/.vim/bundle/cscope-maps
```
After installing the plugin, press ```ctrl```+```\``` followed by ```g``` to find a symbol's definition.

## Build a cscope database
Start with a C or C++ repository. This example uses libco.

[libco](https://github.com/Tencent/libco)
Download the repository.
```sh
cd /path/to/store/dude
git clone https://github.com/Tencent/libco
```
Create a script to build the cscope database for libco.
```sh
cd /path/to/libco
vim tags_gen.sh
```
Add the following.
```sh
DUDE_PATH="/path/to/libco"
find $DUDE_PATH -name "*.h" > $DUDE_PATH/cscope.files
find $DUDE_PATH -name "*.cpp" >> $DUDE_PATH/cscope.files
cscope -b -k -q
echo "database generated"
```
Run the script.
```
sh tags_gen.sh
```
The script does two things.
1. Finds `*.h` files followed by `*.cpp` files in the project and writes their **absolute paths** to `cscope.files`.
2. Builds the index database from the files listed in cscope.files using ```cscope -b -k -q```.

Open any file under libco, such as `example_cond.cpp`. Place the cursor on a symbol and press ```ctrl```+```\``` followed by ```g``` to find its definition. You can also run ```:cs f g symbol_you_care``` in command mode and select the corresponding numbered result.

Adjust the order of the find commands to suit each project, usually with .h files first. You can also skip drivers or modules you do not want to index.

## cscope configuration for indexing the kernel
```sh
#!/bin/bash

TARGET=$1
VALID="false"

#add new linux-kernel dir here
if [ $TARGET = "qcom414" ]; then
LNX_PATH="/home/ruty/ext/qcom414/msm-4.14"
VALID="true"
fi

if [ $TARGET = "oh510" ]; then
LNX_PATH="/home/ruty/ext/linux-kernel/linux"
VALID="true"
fi

if [ $TARGET = "rk3568" ]; then
LNX_PATH="/home/ruty/3568/kernel/linux/linux-5.10"
VALID="true"
fi

if [ $VALID = "true" ]; then

#find paths for files to be linked
echo start to generate cscope.files in $LNX_PATH
find $LNX_PATH                                                                     \
	-path "$LNX_PATH/arch/*" ! -path "$LNX_PATH/arch/arm64*" -prune -o         \
	-path "$LNX_PATH/include/asm-*" -prune -o                                  \
	-path "$LNX_PATH/tmp*" -prune -o                                           \
	-path "$LNX_PATH/Documentation*" -prune -o                                 \
	-path "$LNX_PATH/scripts*" -prune -o                                       \
	-name "*.[chxsS]" -print > $LNX_PATH/cscope.files
echo cscope.files generated !

#generate cscope database
echo change dir
cd $LNX_PATH
echo begin to generate cscope database
cscope -b -k -q
echo database generated in cscope.out
cd -
echo change dir back

fi
```
If you keep several kernel trees on your computer, reuse one script with aliases such as `qcom414` and paths such as ```/home/ruty/ext/qcom414/msm-4.14```. Add an alias to `.zshrc` so you can run ```csgen qcom414``` from anywhere, substituting the alias for the kernel tree you want to index.
```sh
alias csgen="sh /path/to/kernel/cscope/script/csgen.sh"
```
## References
[A Nasty Config Tutorial](https://stackoverflow.com/questions/33676829/vim-configuration-for-linux-kernel-development)


