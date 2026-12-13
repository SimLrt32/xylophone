import numpy as np
import librosa
import os
import pathlib
import shutil
import soundfile as sf


def rms(y, sr, frame_length=2048, hop_length=256):
    """
    This function computes the rms of a signal y and returns its values and its time corresponding values
    
    Parameters
    ----------
    y : list
        Signal 
    
    sr : int
        Sample rate of the signal

    frame_length : int
        Length of analysis frame (in samples) for energy calculation

    hop_length : int
        Hop length for STFT

    Returns
    -------
    rms : list
        Signal corresponding to the rms of the different frames

    times_rms : list
        List containing time values corresponding to the rms computed values for plot purpose
    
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
    y : list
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


def segment(y, sr, hop_length=256):
    """
    This function segments a signal y in different notes
    
    Parameters
    ----------
    y : list
        Signal 
    
    sr : int
        Sample rate of the signal

    hop_length : int
        Hop length for STFT

    Returns
    -------
    
    """

    folder_path = pathlib.Path("D:/Documents/M1_MISTRE/Algorithmique_et_Python/TPMusique/xylophone/files/raw_notes")

    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop_length)
    onset_frames = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr, hop_length=hop_length, delta=0.2)
    samples_onset = librosa.frames_to_samples(onset_frames, hop_length=hop_length)

    offset = 2000

    for i in range(len(samples_onset)):

        start_sample = samples_onset[i] - offset
        if i + 1 < len(samples_onset):
            end_sample = samples_onset[i+1] - offset
        else:
            end_sample = samples_onset[i] + 8*offset

        note = y[start_sample:end_sample]

        _, note_name = fundamental_freq(note, sr)

        sf.write(folder_path.joinpath(note_name + ".wav"), note, sr)