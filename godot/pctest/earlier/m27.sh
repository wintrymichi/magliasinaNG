cd TD_ROOT/prova; S=../work/b22.sh; export ENG=--gpu-profile
for n in 1 2; do for k in A B; do PACK=TD_ROOT/lugano$k bash $S "b27p|G27$k$n|150|--background=1 --traffic=0 --plan=passes|user_x27"; done; done
