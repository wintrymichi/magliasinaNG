cd TD_ROOT/prova; export FREE=1 QUIET=45
python ../work/otto2.py 1 "gioco|F7a|700|--plan=far|user_m_fin" "gioco|F7b|700|--plan=far|user_m_int" "gioco|F7c|700|--plan=far --kmh=160 --kmh2=220|user_m_int" "gioco|F7d|700|--plan=far --kmh=160 --kmh2=220|user_m_fin" > out/far1.txt 2>&1
