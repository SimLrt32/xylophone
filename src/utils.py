import numpy as np
import librosa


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