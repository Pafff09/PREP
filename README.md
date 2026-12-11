<p align="center">
  <img src="./assets/logo.png" width="200" alt="FERAL" />
</p>

<h1 align="center">Preprocess Recordings of Ethological Protocols (PREP)</h1>

GUI-based pipeline using *FFMPEG* allowing for the preprocess of standardised behavioural protocol recordings. Practical use for easier and faster dataset preparation for **machine learning** algorithms and **statistical analysis**. 

<div style="text-align: center;">

  ## Features
  <img src="./assets/features.png" alt="Features" width="1600" style="display: block; margin: 0 auto;">

  ## Exemple of Usage  
  <img src="./assets/gui_usage.png" alt="Exemple of usage" width="1600" style="display: block; margin: 0 auto;">
</div>

# Installation & Set-up

- [Install FFMPEG](https://ffmpeg.org/download.html) (adding it to PATH is not necessary)

- Clone this repository

- Run ```src/py/setup.py``` to set up dependencies (alternatively type ```python install -r requirements.txt```)

- Run ```GUI.py```

- In home page (default) set FFMPEG.exe path (in FFMPEG directory ```bin\ffmpeg.exe```)

### System Requirements

- Python 3.10+
- FFMPEG
- Linux (bash). Windows (powershell). No idea on Mac

# Features

### - **Cap video FPS**

    Input : <str> Directory containing video files
              (it must only contain the files that will be capped)
            <int> Number of FPS to cap the video
              (lower than the video's FPS)

    Ouput : <str> Directory where the files will be saved with the desired FPS in format .mp4

### - **Contrast and Brightness**

    Input : <str> Directory containing video files
              (it must only contain the files that will be contrasted)
            <int> Brightness slider - 0 to 255
            <int> Constrast slider  - 0 to 255

    Canva : Matplotlib fig with pre-visualiser of one frame from the video
            [left arrow]  : move to previous frame
            [right arrow] : move to next frame 

    Ouput : <str> Directory where the files will be saved with the desired contrast and brightness

### - **Multi-crop video based on Edge Detection**

    Input : <str> Directory containing video files
              (it must only contain the files that will be cropped)
            <int> Canny threshold min slider  - 0 to 255
            <int> Canny threshold max slider  - 0 to 255
            <int> Buffer size around contours - 0 to 255

    Process : Matplotlib fig with pre-visualiser of one frame from the video
                Edge detection to find contours
                  [Left-click]  : on contour to establish bounding box
                  [Right-click] : on contour to deselect bounding box
                [B] Activate/Deactivate Manual bounding box mode
                  [Right-click] : drag the manual bounding box
                Rename the contours directly in the GUI

    Ouput : <str> Directory where the cropped files will be saved with the name given in the process

### - **Mask Video areas**

    Input : <str> Directory containing video files
              (it must only contain the files that will be masked)

    Process : Matplotlib fig with pre-visualiser of one frame from the video
                [Right-click] : Drag a box to establish a rectagular zone to mask
                Add or Delete masks
                Color Wheel : Select the color of the mask (alpha values not supported yet)

    Ouput : <str> Directory where the files will be saved with the mask


### - **Letter Box video into a given size**

    Input : <str> Directory containing video files
              (it must only contain the files letter boxed)
            Color Wheel : Select the color of the mask (alpha values not supported yet)
            <width>  : Width of the desired video
            <height> : Height of the desired video

    Ouput : <str> Directory where the files will be saved with the desired contrast and brightness$

# Click/Key bindings

    LEFT CLICK  - Select contours in "Crop" or create manual boxes in both "Crop" and "Mask"

    RIGHT CLICK - Deselect selected boxes in "Crop"

    LEFT ARROW  - Goes to previous frame in each video

    RIGHT ARROW - Goes to next frame in each video

    B           - Toggles manual mode in "Crop" to draw a manual bounding box

    ENTER       - Applies filters and moves to the next video ("Constrast", "Crop" & "Mask")

    SPACE       - Play/Pause video player ("Cap FPS", "Contrast")

## AI disclosure

Qwen 3.5 9B using llama.cpp was used to improve syntax.

## Citation

Feel free to cite this repository! :D

## Authors

Pedro Ferreira (University of Lausanne)

---