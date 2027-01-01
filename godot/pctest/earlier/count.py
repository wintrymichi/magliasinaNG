for n in ("body","door_fr","interior"):
    print(n,[(i[0],len(i[3])) for i in p["parts"][n][0].items if len(i[3])>250])
print("wheel",[(i[0],len(i[3])) for i in p["wheel"].items if len(i[3])>100])
print("sw",[(i[0],len(i[3])) for i in p["steering"][0].items])
