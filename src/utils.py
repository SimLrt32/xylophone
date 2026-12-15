import numpy as np
import librosa
import pathlib
import soundfile as sf


def rms(y, sr, frame_length=2048, hop_length=256):
    """
    This function computes the rms of a signal y and returns its values and its time corresponding values
    
    Parameters
    ----------
    y : np.ndarray
        Signal 
    
    sr : int
        Sample rate of the signal

    frame_length : int
        Length of analysis frame (in samples) for energy calculation

    hop_length : int
        Hop length for STFT

    Returns
    -------
    rms : np.ndarray
        Signal corresponding to the rms of the different frames

    times_rms : np.ndarray
        Array containing time values corresponding to the rms computed values for plot purpose
    
    """

    rms = librosa.feature.rms(y=y, frame_length=frame_length, hop_length=hop_length)[0]
    
    frames = np.arange(len(rms))
    times_rms = librosa.frames_to_time(frames, sr=sr, hop_length=hop_length)

    return rms, times_rms


def fundamental_freq(y, sr):
    """
    This function gives the fundamental frequency of the signal and the associated note
    
    Parameters
    ----------
    y : np.ndarray
        Signal 
    
    sr : int
        Sample rate of the signal

    Returns
    -------
    fundamental_hz : float
        The fundamental frequency in Hz of the signal y

    note_name : str
        The corresponding name of the note
    
    """

    fmin = librosa.note_to_hz("C2")
    fmax = librosa.note_to_hz("C8")
    f0, voiced_flag, voiced_probs = librosa.pyin(y, fmin=fmin, fmax=fmax, sr=sr)

    valid_f0 = f0[voiced_flag & ~np.isnan(f0)]

    fundamental_hz = float(np.median(valid_f0))
    note_name = librosa.hz_to_note(fundamental_hz)

    return fundamental_hz, note_name


def segment(y, sr, folder_path, hop_length=256):
    """
    This function segments a signal y in different notes
    
    Parameters
    ----------
    y : np.ndarray
        Signal 
    
    sr : int
        Sample rate of the signal

    folder_path : str or Path
        Path of the folder which will contain the segmented raw notes

    hop_length : int
        Hop length for STFT
    
    """

    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop_length)
    onset_frames = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr, hop_length=hop_length, delta=0.3)
    samples_onset = librosa.frames_to_samples(onset_frames, hop_length=hop_length)

    offset = 1000

    for i in range(len(samples_onset)):

        start_sample = samples_onset[i] - offset
        if i + 1 < len(samples_onset):
            end_sample = samples_onset[i+1] - offset
        else:
            end_sample = samples_onset[i] + 18*offset

        note = y[start_sample:end_sample]

        _, note_name = fundamental_freq(note, sr)

        sf.write(folder_path.joinpath(note_name + ".wav"), note, sr)


def normalize_peak(y, target_peak=1.0):
    """
    This function normalizes a signal y in order that its absolute maximum is equal to target_peak 
    
    Parameters
    ----------
    y : np.ndarray
        Signal 
    
    target_peak : float
        The absolute maximum of the normalized signal will be equal to this value

    Returns
    -------
    y_norlalized : np.ndarray
        Signal which has been normalized
    
    """

    peak = np.max(np.abs(y))

    if peak == 0.0:
        return y
    
    y_normalized = y * (target_peak / peak)

    return y_normalized


def build_list_target_notes(start_octave=4, num_octaves=3):
    """
    This function returns the list with all chromatics notes for num_octaves from start_octave
    
    Parameters
    ----------
    start_octave : int
        Lowest octave that will be in the list
    
    num_octaves : int
        Number of octaves that will be represented in the list

    Returns
    -------
    notes_name = list
        List of all chromatics notes for the wanted number of octaves
    
    """

    SEMITONES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    notes = []
    for oct_i in range(num_octaves):
        octave = start_octave + oct_i
        for name in SEMITONES:
            notes.append(name + str(octave))
    return notes


def generate_chromatic_set(input_folder_path, output_folder_path, start_octave=4, num_octaves=3, target_sr=22050, target_peak=1.0):
    """
    This function returns the list with all chromatics notes for num_octaves from start_octave
    
    Parameters
    ----------
    input_folder_path : str or Path
            Path of the folder which contains the segmented raw notes

    output_folder_path : str or Path
            Path of the folder which will contain the full chromatic notes

    start_octave : int
        Lowest octave that will be in the list
    
    num_octaves : int
        Number of octaves that will be represented in the list

    target_sr : int
        Sample rate of the generated notes

    target_peak : float
        The absolute maximum of the normalized signal will be equal to this value
    
    """

    sources = {}
    for wav_file in input_folder_path.glob("*.wav"):

        y, sr = librosa.load(wav_file, sr=target_sr, mono=True)
        y = normalize_peak(y, target_peak=target_peak)
        midi_num = int(librosa.note_to_midi(wav_file.stem))
        sources[midi_num] = (wav_file.name, y, sr)

    target_notes = build_list_target_notes(start_octave=start_octave, num_octaves=num_octaves)
    for note_name in target_notes:
        target_midi = int(librosa.note_to_midi(note_name))
        output_file = output_folder_path.joinpath(note_name + ".wav")

        if note_name in sources:
            _, note_src, sr_src = sources[target_midi]
            sf.write(output_file, note_src, sr_src)

        else:
            closest_midi = min(sources.keys(), key=lambda m: abs(target_midi - m))
            _, note_src, sr_src = sources[closest_midi]
            n_steps = float(target_midi - closest_midi)

            note_shifted = librosa.effects.pitch_shift(y=note_src, sr=sr_src, n_steps=n_steps, bins_per_octave=12)
            note_shifted = normalize_peak(note_shifted, target_peak=target_peak)

            sf.write(output_file, note_shifted, sr_src)