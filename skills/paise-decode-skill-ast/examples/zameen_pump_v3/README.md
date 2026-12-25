# Example: "Papa ki zameen: pump ya bikri?" (v3 look, 30 s, 9:16, no voice)
The 1.1M-reference look: a true 3D iso diorama (road, moving cars, glowing plot, signpost, a petrol pump building
up, status pills), a glossy 3D character on night bokeh, yellow giant-number boards joined by a whip, a ruled notebook
with a red ring around the zero, a green-vs-red VS board and a purple count-up board. No dots anywhere. The camera on
every 2D scene is automatic (punches on landings, VS whips, notebook glide).
    python scripts/preel.py init MYPROJECT && cp examples/zameen_pump_v3/plan.json MYPROJECT/
    python scripts/preel.py build MYPROJECT && python scripts/preel.py storyboard MYPROJECT
Lines like "KHAALI ZAMEEN" are placeholders: write your own for public videos.
