cd TD_ROOT/prova; B="--traffic=1 --background=1"
bash ../work/b22.sh "b22p|X22fxcold|300|$B --plan=fx|user_cold22b"
for b in 20 22; do for r in 0 1; do bash ../work/b22.sh "b${b}p|A${b}_$r|420|$B --plan=asphalt --relief=$r|user_x$b"; done; done
