"""List geometry-node types about grids / volumes / curves / text and their sockets (Blender -b --factory-startup)."""
import bpy, sys
out = sys.argv[sys.argv.index('--') + 1]
t = bpy.data.node_groups.new('probe', 'GeometryNodeTree')
names = [c for c in dir(bpy.types) if c.startswith('GeometryNode')]
lines = []
for nm in sorted(names):
    low = nm.lower()
    if not any(k in low for k in ('grid', 'volume', 'string', 'text', 'font', 'fill', 'resample', 'curvetopoints',
                                 'duplicate', 'accumulate', 'splineparam', 'splinelength', 'curvetangent',
                                 'boundbox', 'separatecomponents', 'meshtocurve', 'pointstocurves', 'sdf')):
        continue
    try:
        n = t.nodes.new(nm)
    except Exception as e:
        lines.append('%s: cannot create (%s)' % (nm, e))
        continue
    ins = ['%s:%s' % (s.name, s.type) for s in n.inputs]
    outs = ['%s:%s' % (s.name, s.type) for s in n.outputs]
    props = [p.identifier for p in n.bl_rna.properties if p.identifier not in bpy.types.Node.bl_rna.properties.keys()]
    lines.append('%s\n   in: %s\n   out: %s\n   props: %s' % (nm, ins, outs, props))
import addon_utils
lines.append('svg addon: %s' % (addon_utils.check('io_curve_svg'),))
lines.append('import_curve ops: %s' % [o for o in dir(bpy.ops.import_curve)])
lines.append('wm svg: %s' % [o for o in dir(bpy.ops.wm) if 'svg' in o])
open(out, 'w').write('\n'.join(lines))
print('PROBE done', len(lines))
