import os

def afficher_arborescence(chemin, prefix="", file_handle=None):
    fichiers = sorted(os.listdir(chemin))
    for i, fichier in enumerate(fichiers):
        chemin_complet = os.path.join(chemin, fichier)
        is_last = i == len(fichiers) - 1
        branche = "└── " if is_last else "├── "
        ligne = prefix + branche + fichier
        print(ligne)
        if file_handle:
            file_handle.write(ligne + "\n")
        if os.path.isdir(chemin_complet):
            extension = "    " if is_last else "│   "
            afficher_arborescence(chemin_complet, prefix + extension, file_handle)

if __name__ == "__main__":
    dossier_racine = os.path.dirname(os.path.abspath(__file__))
    print(f" Arborescence du dossier : {dossier_racine}\n")

    with open("arborescence.txt", "w", encoding="utf-8") as f:
        f.write(f" Arborescence du dossier : {dossier_racine}\n\n")
        afficher_arborescence(dossier_racine, file_handle=f)

    print("\n Arborescence enregistrée dans 'arborescence.txt'")
