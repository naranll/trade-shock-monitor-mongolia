import importlib.metadata as m

# Only the packages this project actually uses (plus the ones pandas needs).
names = ["pandas", "numpy", "openpyxl", "xlrd", "pyarrow", "ipykernel",
         "matplotlib", "python-dateutil", "pytz", "tzdata", "et-xmlfile", "pytest",
         "nbformat", "nbclient", "nbconvert"]

lines = []
for n in names:
    try:
        lines.append(f"{n}=={m.version(n)}")      # e.g. pandas==2.2.3
    except m.PackageNotFoundError:
        print("not installed, skipped:", n)

with open("requirements.txt", "w", encoding="ascii") as f:
    f.write("\n".join(lines) + "\n")
print(open("requirements.txt").read())