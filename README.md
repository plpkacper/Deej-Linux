# Deej-Linux
A linux desktop client for the Deej Project written in Python

A simple python script made with the help of ChatGPT to read the values coming from a Deej device and apply them to a pipewire audio stream. 

It has been working reliably for me for over a month now so feel free to try it out.

## Link to Deej Project: 
https://github.com/omriharel/deej

# Compatibility

I developed this specifically on Fedora 42/43 so I am not sure if it will work elsewhere but if your distro uses PipeWire it should work. It uses the "pactl" command in terminal to grab the sinks and match them to the sliders defined in the config so if you can run that command it should work!

The script prints a log next to the file for troubleshooting and will send a notification to KDE if the device seems to be disconnected or it can't read its serial connection. 

# Config

There is a config file attached that can be a starting point for you, it just needs to be placed next to the py file to work. You can use square brackets to have the slider control multiple applications, master for overall volume control and unbound for all apps that are not being controlled by specific sliders. I made sure to have it be the same as the original deej config file. 

There is also a section on setting up the faders, the min max values can stay the same unless you modify your firmware. 

The exp value is the exponent value which turns the linear values of the faders into a logarithmic curve for a more linear volume increase. Sounds counter-intuitive but it works. This was implemented because the Windows sound pipeline works differently to the PipeWire pipeline, in Windows the volume increases logarithmically by default, the PipeWire one is linear. Windows at 20% will be quieter than PipeWire at 20%. Do correct me if I am wrong but after implementing this I was much happier with how the slider to volume ratio worked. The default value is 0.4 after testing a bunch of values myself though do feel free to modify and test out what works for you.


# Installation

Bear with me for these. 

## Fedora
Download this repo as a zip or from releases.

Install the dependencies.
```
sudo dnf install -y python3 python3-pip pulseaudio-utils
```
Install pyserial
```
pip install pyserial
```

### (Optional) Find stream names for use in the config file
I made a little helper to list the available stream names, to use it, MAKE SURE THE AUDIO YOU WANT TO CONTROL IS PLAYING SOMETHING, it won't work otherwise as streams are made and killed dynamically and they can even be killed when paused. 

To run the script open the folder in Konsole and run the following command. 
```
python3 listStreams.py
```
It will output something similar to this:
```
Active PulseAudio streams:
- Raw Name: 'Firefox' | Sink IDs: ['243765'] | Config Name: 'firefox'
- Raw Name: 'spotify' | Sink IDs: ['254875'] | Config Name: 'spotify'
```
You can ignore the raw name and sink ID. The config name is what you're looking for and you can use that for the config.json file. 

### To run in terminal
Open the folder in Konsole and run the following command.
```
python3 Deej.py
```

### To make it run as a system service
I recommend trying out the terminal option first to make sure everything is working correctly. 
Create service file
```
mkdir -p ~/.config/systemd/user
nano ~/.config/systemd/user/deejpy.service
```
Paste the following, changing the directory to where the Deej.py file is stored (make sure it is actually pointing towards the file not just the directory)
```
[Unit]
Description=DeejPy Volume Controller
After=default.target

[Service]
ExecStart=/usr/bin/python3 *your directory*/Deej.py
WorkingDirectory=*your directory*
Restart=on-failure

[Install]
WantedBy=default.target
```
Refresh systemd and enable the new service
```
systemctl --user daemon-reload
systemctl --user enable --now deejpy.service
```
Now you can check the status of the service to see if it's working
```
systemctl --user status deejpy.service
```
You should be done!



















