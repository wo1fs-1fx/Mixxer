import bpy
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, 3973
print('PRV0', sc.use_preview_range, sc.frame_preview_start, sc.frame_preview_end)
sc.frame_preview_end = max(1179, sc.frame_preview_end)
print('PRV1', sc.use_preview_range, sc.frame_preview_start, sc.frame_preview_end)
sc.frame_preview_start = 1043
print('PRV2', sc.use_preview_range, sc.frame_preview_start, sc.frame_preview_end)
sc.frame_preview_end = 1179
print('PRV3', sc.use_preview_range, sc.frame_preview_start, sc.frame_preview_end)
sc.use_preview_range = True
print('PRV4', sc.use_preview_range, sc.frame_preview_start, sc.frame_preview_end)
