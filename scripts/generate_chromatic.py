import pathlib
import librosa
import sys
import src.utils

def main(instrument, start_octave, num_octave):

    files_folder = pathlib.Path(__file__).resolve().parent.parent.joinpath("files")

    input_folder = files_folder.joinpath(instrument).joinpath("raw_notes")

    output_folder = files_folder.joinpath(instrument).joinpath("generated_notes")
    output_folder.mkdir(parents=True, exist_ok=True)

    SR_CIBLE = 22050
    
    src.utils.generate_chromatic_set(input_folder, output_folder, start_octave=start_octave, num_octaves=num_octave, target_sr=SR_CIBLE, target_peak=1.0)



if __name__ == "__main__":
    instrument = sys.argv[1] if len(sys.argv) > 1 else "xylo"
    start_octave = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    num_octave = int(sys.argv[3]) if len(sys.argv) > 2 else 3
    main(instrument, start_octave, num_octave)