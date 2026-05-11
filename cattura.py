import cv2
import numpy as np
import mss
import pyaudio
import wave
import threading
import time
from datetime import datetime
from moviepy.editor import VideoFileClip, AudioFileClip

class CatturaSchermoAudio:
    def __init__(self):
        self.registrazione_attiva = False
        self.frame_count = 0
        
    def cattura_audio(self, filename, sample_rate=44100, channels=2):
        """Thread per catturare l'audio"""
        CHUNK = 1024
        FORMAT = pyaudio.paInt16
        
        p = pyaudio.PyAudio()
        
        # Trova il dispositivo audio di sistema (loopback)
        device_index = None
        for i in range(p.get_device_count()):
            dev_info = p.get_device_info_by_index(i)
            # Cerca dispositivi stereo mix o loopback
            if 'stereo mix' in dev_info['name'].lower() or 'loopback' in dev_info['name'].lower():
                device_index = i
                break
        
        if device_index is None:
            print("\nATTENZIONE: Dispositivo audio loopback non trovato!")
            print("L'audio potrebbe non essere catturato correttamente.")
            print("\nPer Windows: Abilita 'Stereo Mix' nelle impostazioni audio")
            print("Per Linux: Installa pulseaudio e configura il loopback")
            print("Per Mac: Installa BlackHole o Soundflower\n")
        
        stream = p.open(
            format=FORMAT,
            channels=channels,
            rate=sample_rate,
            input=True,
            input_device_index=device_index,
            frames_per_buffer=CHUNK
        )
        
        frames = []
        
        print("Cattura audio avviata...")
        
        while self.registrazione_attiva:
            try:
                data = stream.read(CHUNK, exception_on_overflow=False)
                frames.append(data)
            except Exception as e:
                print(f"Errore cattura audio: {e}")
                break
        
        stream.stop_stream()
        stream.close()
        p.terminate()
        
        # Salva l'audio in un file WAV
        wf = wave.open(filename, 'wb')
        wf.setnchannels(channels)
        wf.setsampwidth(p.get_sample_size(FORMAT))
        wf.setframerate(sample_rate)
        wf.writeframes(b''.join(frames))
        wf.close()
        
        print("Cattura audio completata")
    
    def cattura_video(self, monitor_num=2):
        """Cattura video e audio dal secondo schermo"""
        
        with mss.mss() as sct:
            monitors = sct.monitors
            
            print("Monitor disponibili:")
            for i, monitor in enumerate(monitors):
                print(f"  {i}: {monitor}")
            
            if len(monitors) < 3:
                print("\nATTENZIONE: Secondo monitor non trovato!")
                print("Verrà utilizzato il monitor principale.")
                monitor_num = 1
            else:
                monitor_num = monitor_num if monitor_num < len(monitors) else 1
            
            monitor = monitors[monitor_num]
            print(f"\nCattura del monitor {monitor_num}: {monitor}")
            
            # Nomi file con timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            video_temp = f"video_temp_{timestamp}.mp4"
            audio_temp = f"audio_temp_{timestamp}.wav"
            filename_finale = f"cattura_completa_{timestamp}.mp4"
            
            # Configurazione video
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            width = monitor["width"]
            height = monitor["height"]
            fps = 20.0
            
            out = cv2.VideoWriter(video_temp, fourcc, fps, (width, height))
            
            print(f"\nRegistrazione in corso...")
            print(f"Output finale: {filename_finale}")
            print("Premi 'q' nella finestra di preview per terminare")
            
            # Avvia thread per cattura audio
            self.registrazione_attiva = True
            audio_thread = threading.Thread(
                target=self.cattura_audio, 
                args=(audio_temp,)
            )
            audio_thread.start()
            
            start_time = time.time()
            
            try:
                while True:
                    screenshot = sct.grab(monitor)
                    frame = np.array(screenshot)
                    frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                    
                    out.write(frame)
                    self.frame_count += 1
                    
                    # Preview ridimensionata
                    preview = cv2.resize(frame, (width // 2, height // 2))
                    cv2.imshow('Cattura - Premi Q per uscire', preview)
                    
                    if cv2.waitKey(1) & 0xFF == ord('q'):
                        break
                        
            except KeyboardInterrupt:
                print("\nInterrotto dall'utente")
            
            finally:
                # Ferma registrazione
                self.registrazione_attiva = False
                duration = time.time() - start_time
                
                out.release()
                cv2.destroyAllWindows()
                
                # Aspetta che l'audio finisca
                audio_thread.join()
                
                print("\nUnione video e audio in corso...")
                
                try:
                    # Combina video e audio
                    video_clip = VideoFileClip(video_temp)
                    audio_clip = AudioFileClip(audio_temp)
                    
                    final_clip = video_clip.set_audio(audio_clip)
                    final_clip.write_videofile(
                        filename_finale, 
                        codec='libx264',
                        audio_codec='aac',
                        fps=fps
                    )
                    
                    video_clip.close()
                    audio_clip.close()
                    
                    # Rimuovi file temporanei
                    import os
                    os.remove(video_temp)
                    os.remove(audio_temp)
                    
                    print(f"\n--- Registrazione completata ---")
                    print(f"File salvato: {filename_finale}")
                    print(f"Durata: {duration:.2f} secondi")
                    print(f"Frame catturati: {self.frame_count}")
                    print(f"FPS medio: {self.frame_count/duration:.2f}")
                    
                except Exception as e:
                    print(f"\nErrore durante l'unione: {e}")
                    print(f"File video salvato come: {video_temp}")
                    print(f"File audio salvato come: {audio_temp}")
                    print("Puoi unirli manualmente con un editor video")


def lista_dispositivi_audio():
    """Elenca tutti i dispositivi audio disponibili"""
    p = pyaudio.PyAudio()
    print("\n=== Dispositivi audio disponibili ===")
    for i in range(p.get_device_count()):
        info = p.get_device_info_by_index(i)
        print(f"{i}: {info['name']}")
        print(f"   Canali input: {info['maxInputChannels']}")
        print(f"   Sample rate: {int(info['defaultSampleRate'])} Hz")
    p.terminate()


if __name__ == "__main__":
    print("=" * 50)
    print("CATTURA VIDEO E AUDIO SECONDO SCHERMO")
    print("=" * 50)
    
    lista_dispositivi_audio()
    
    print("\n\nVuoi procedere con la cattura? (s/n): ", end="")
    risposta = input().lower()
    
    if risposta == 's':
        catturatore = CatturaSchermoAudio()
        catturatore.cattura_video(monitor_num=2)
    else:
        print("Operazione annullata.")