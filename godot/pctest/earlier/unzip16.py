import zipfile,sys,os
z=zipfile.ZipFile(sys.argv[1]); d=sys.argv[2]
for i in z.infolist(): print(i.file_size,i.filename)
assert not z.testzip() and not any(n.startswith(('/','\\')) or '..' in n or ':' in n for n in z.namelist())
assert not os.path.exists(d); z.extractall(d)
