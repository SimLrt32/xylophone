import pathlib
import librosa
import sys
import src.utils

def main(instrument, wav_file="xylo_do_majeur.wav"):

    files_folder = pathlib.Path(__file__).resolve().parent.parent.joinpath("files")

    output_folder = files_folder.joinpath(instrument).joinpath("raw_notes")
    output_folder.mkdir(parents=True, exist_ok=True)

    wav_file_path = files_folder.joinpath(wav_file)
    SR_CIBLE = 22050
    
    y, sr = librosa.load(wav_file_path, sr=SR_CIBLE, mono=True)

    src.utils.segment(y, sr, output_folder)



if __name__ == "__main__":
    instrument = sys.argv[1] if len(sys.argv) > 1 else "xylo"
    wav_file = sys.argv[2] if len(sys.argv) > 2 else "xylo_do_majeur.wav"
    main(instrument, wav_file)