import numpy as np
import matplotlib.pyplot as plt
import librosa
import src.utils



def plot_signal_spectrogram(y, sr, title):
    """
    This function plots the evolution of the signal y in time and its spectrogramm on the same graph
    
    Parameters
    ----------
    y : list
        Signal 
    
    sr : int
        Sample rate of the signal

    title : str
        Signal's name that will be written on the top of the plot

    
    """

    t=np.arange(len(y))/sr
    fig, ax=plt.subplots(2,1, figsize=(13,7), constrained_layout=True)
    ax[0].plot(t,y, lw=.6); ax[0].set(xlabel="Temps (s)", ylabel="Amplitude", title=title)
    D=librosa.stft(y, n_fft=2048, hop_length=256)
    librosa.display.specshow(librosa.amplitude_to_db(np.abs(D), ref=np.max), sr=sr,
                             hop_length=256, x_axis='time', y_axis='hz', ax=ax[1], cmap='magma')
    ax[1].set(title="Spectrogramme STFT (dB)", ylim=(0,5000)); fig.colorbar(ax[1].collections[0], ax=ax[1], format='%+2.0f dB')
    plt.show()
    plt.close()


def plot_temporal_envelope(y, sr):
    """
    This function plots the evolution of the signal y in time and its temporal envelope on the same graph
    
    Parameters
    ----------
    y : list
        Signal 
    
    sr : int
        Sample rate of the signal
    
    """

    rms, times_rms = src.utils.rms(y=y, sr=sr, frame_length=2048, hop_length=256)

    samples = np.arange(len(y))
    times_y = librosa.samples_to_time(samples, sr=sr)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True)

    ax1.plot(times_y, y, label='Signal audio')
    ax1.set_ylabel('Amplitude')
    ax1.set_title('Signal temporel')

    ax2.plot(times_rms, rms, linewidth=2, label='Enveloppe (RMS)')
    ax2.set_xlabel('Temps (secondes)')
    ax2.set_ylabel('Amplitude RMS')
    ax2.set_title('Enveloppe temporelle (profil ADSR)')

    plt.tight_layout()
    plt.show()
    plt.close()