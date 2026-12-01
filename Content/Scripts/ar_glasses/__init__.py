"""
RayNeo Air 2 AR glasses in pure Python: no C#, .NET or XRSDK.dll.

coords.py         Unity <-> Unreal quaternions (no UE imports)
fusion.py         gyro + accelerometer -> head rotation (no UE imports)
rayneo.py         the glasses over USB HID, Windows only (no UE imports)
head_tracking.py  turns the player's camera with the glasses (the L key)
test_ar_glasses.py  run it with plain Python; see its docstring
"""
