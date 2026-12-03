import os


user = user = os.getenv("USERPROFILE")
# C:\Users\FKJN\COWI\SOFiSTiK - Project Examples Mirrored From Git
cowi = "COWI"
folder = "SOFiSTiK - Project Examples Mirrored From Git"

path = os.path.join(user, cowi, folder)
print(user)
print(path)