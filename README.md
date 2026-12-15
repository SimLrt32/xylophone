# xylophone

Quelques consignes pour utiliser ce projet sur votre machine. Tout d'abord vous devez cloner ce dépôt sur votre machine

Il est conseillé d'utiliser un environnement virtuel pour éviter tout problème de dépendances et de versions. Pour cela commencer par créer un environnement virtuel avec la commande :
    python3 -m venv .venv

Ensuite si vous êtes sur Linux :
    source .venv/bin/activate

Si vous êtes sur Windows :
    .venv\Scripts\Activate

Sur Windows il se peut qu'il soit nécessaire d'effectuer cette commande avant de pouvoir activer l'environnement
    Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process

Ensuite installer les librairies nécessaires au projet :
    pip install -r requirements.txt

Maintenant vous pouvez exécuter les différents scripts présents dans le répertoire /scripts :

    python -m scripts.segment_wav 
    
    (ce script peut prendre également deux arguments en plus, instrument et wav_file, par défaut instrument=xylo et wav_file="xylo_do_majeur.wav")


    python -m scripts.generate_chromatic

    (ce script peut prendre également trois arguments en plus, instrument, start_octave et num_octave, par défaut instrument=xylo et start_octave=4 et num_octave=3)


    python -m scripts.main

    (ce script peut prendre également des arguments en plus, vous pouvez rajouter --help à la fin de la commande d'exécution pour plus de détails sur ces paramètres)