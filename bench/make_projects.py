import sys,os
T=sys.argv[1]
def proj(d,name,main):
    open(f"{d}/project.godot","w").write(f'config_version=5\n\n[application]\n\nconfig/name="{name}"\nrun/main_scene="res://{main}"\nconfig/features=PackedStringArray("4.8", "GL Compatibility")\n\n[rendering]\n\nrenderer/rendering_method="gl_compatibility"\n')
def scene(p,n):
    o=['[gd_scene format=3]\n','[sub_resource type="Gradient" id="g1"]\n','[sub_resource type="GradientTexture2D" id="t1"]\ngradient = SubResource("g1")\nwidth = 32\n','[node name="Main" type="Node2D"]\n']
    groups=max(1,n//100); c=0
    for g in range(groups):
        o.append(f'[node name="G{g}" type="Node2D" parent="."]\n'); c+=1
        for i in range(99):
            if c>=n: break
            o.append(f'[node name="N{i}" type="Node2D" parent="G{g}"]\nposition = Vector2({i}, {g})\n'); c+=1
    o.append('[node name="Pic" type="Sprite2D" parent="."]\ntexture = SubResource("t1")\n')
    open(p,"w").write("\n".join(o))
proj(f"{T}/small","bench_small","main.tscn"); scene(f"{T}/small/main.tscn",100)
proj(f"{T}/big","bench_big","main.tscn"); scene(f"{T}/big/main.tscn",10000)
for d in("small","big"): open(f"{T}/{d}/player.gd","w").write("extends Node2D\n\nvar speed := 100.0\n\nfunc _process(delta: float) -> void:\n\tposition.x += speed * delta\n")
