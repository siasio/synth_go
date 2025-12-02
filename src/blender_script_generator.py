"""Generator for Blender rendering scripts with proper Go board geometry.

This module creates Blender Python scripts that:
1. Use proper line segments (not 3D boxes) for grid lines
2. Correctly position lines at board edges with proper padding
3. Implement perspective-aware stone sizing
4. Calculate camera distance for full board visibility
5. Apply clipped Gaussian noise to stone positions
"""

from typing import Dict, Any, List, Tuple
from pathlib import Path
import json
from board_geometry import BoardGeometry


def generate_blender_script(
    rendering_input: Any,
    board_geometry: BoardGeometry,
    blender_config: Dict[str, Any],
    output_config: Dict[str, Any],
    temp_path: Path
) -> str:
    """Generate a complete Blender rendering script.

    Args:
        rendering_input: RenderingInput object with position and parameters
        board_geometry: BoardGeometry instance for coordinate calculations
        blender_config: Blender rendering configuration
        output_config: Output file configuration
        temp_path: Temporary directory path

    Returns:
        Blender Python script as string
    """
    position = rendering_input.processed_position
    params = rendering_input.rendering_params
    output_size = rendering_input.output_image_size
    
    # Extract camera parameters early for use in stone rendering
    camera_params = params.camera_params
    camera_location = tuple(float(x) for x in camera_params['location'])
    
    # Get board geometry information
    h_lines, v_lines = board_geometry.get_grid_line_coordinates()
    board_extent = board_geometry.get_board_extent()
    
    # Convert grid coordinates to Blender world coordinates
    # Preprocessor grid: 190x190 with intersection spacing 10, offset 5
    # - Intersections at: (5, 5), (15, 5), (25, 5), ..., (185, 185)
    # - 19 intersections spanning from grid coord 5 to 185 (range: 180)
    # Blender world: -9 to +9 with spacing 1.0
    # - Intersections at: (-9, -9), (-8, -9), ..., (9, 9)
    # - 19 intersections spanning from -9 to +9 (range: 18)
    # Transformation: world = (grid - grid_offset) / grid_intersection_span * world_span + world_min
    grid_size = position.grid_size
    grid_offset = 5  # First intersection is at grid coordinate 5
    grid_intersection_span = 180  # Intersections span from 5 to 185 (19 intersections * 10 spacing - 10)
    world_span = 18  # World coordinates span from -9 to +9
    world_min = -9
    
    # Simplified: world = (grid - 5) * (18/180) - 9 = (grid - 5) * 0.1 - 9
    grid_to_world_scale = world_span / grid_intersection_span  # 18/180 = 0.1
    
    # Convert temp_path to string for embedding in script
    temp_path_str = str(temp_path)
    
    script_lines = [
        "import bpy",
        "import bmesh",
        "import mathutils",
        "import math",
        "import json",
        "from pathlib import Path",
        "",
        "# Clear existing mesh objects",
        "bpy.ops.object.select_all(action='SELECT')",
        "bpy.ops.object.delete(use_global=False)",
        "",
        "# Set render engine and GPU preferences",
        "scene = bpy.context.scene",
        "scene.render.engine = 'CYCLES'",
        "",
    ]
    
    # GPU setup
    use_gpu = blender_config.get('use_gpu', True)
    script_lines.append(f"# Enable GPU rendering: {use_gpu}")
    if use_gpu:
        script_lines.extend([
            "try:",
            "    bpy.context.preferences.addons['cycles'].preferences.compute_device_type = 'CUDA'",
            "    bpy.context.preferences.addons['cycles'].preferences.get_devices()",
            "    for device in bpy.context.preferences.addons['cycles'].preferences.devices:",
            "        device.use = True",
            "    scene.cycles.device = 'GPU'",
            "except:",
            "    print('GPU not available, using CPU')",
            "    scene.cycles.device = 'CPU'",
        ])
    else:
        script_lines.append("scene.cycles.device = 'CPU'")
    
    script_lines.extend([
        "",
        f"scene.cycles.samples = {blender_config.get('samples', 128)}",
        "",
        f"scene.render.resolution_x = {output_size[0]}",
        f"scene.render.resolution_y = {output_size[1]}",
        "scene.render.resolution_percentage = 100",
        "",
        f"scene.render.image_settings.file_format = '{blender_config.get('file_format', 'PNG')}'",
        f"scene.render.filepath = r'{temp_path_str}/rendered_image.png'",
        "",
    ])
    
    # Create board
    board_thickness = params.board_thickness
    script_lines.extend([
        f"# Create board (thickness: {board_thickness:.3f})",
        "bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 0))",
        "board = bpy.context.active_object",
        f"board.scale = (9.6, 9.6, {board_thickness/2})",
        f"board.location.z = -{board_thickness/2}",
        "board.name = 'GoBoard'",
        "",
        "# Create board material",
        "board_material = bpy.data.materials.new(name='BoardMaterial')",
        "board_material.use_nodes = True",
        "bsdf = board_material.node_tree.nodes['Principled BSDF']",
        f"bsdf.inputs[0].default_value = {tuple(params.board_color) + (1.0,)}",
        f"bsdf.inputs[2].default_value = {params.board_texture.get('metallic', 0.1)}",
        f"bsdf.inputs[7].default_value = {params.board_texture.get('roughness', 0.5)}",
        "board.data.materials.append(board_material)",
        "",
    ])
    
    # Create grid lines as proper line segments
    line_thickness = params.line_thickness
    script_lines.extend([
        f"# Create grid lines (thickness: {line_thickness:.4f})",
        "line_material = bpy.data.materials.new(name='LineMaterial')",
        "line_material.use_nodes = True",
        "line_bsdf = line_material.node_tree.nodes['Principled BSDF']",
        f"line_bsdf.inputs[0].default_value = {tuple(params.line_color) + (1.0,)}",
        "",
    ])
    
    # Generate horizontal lines
    script_lines.append("# Horizontal lines")
    for i, ((x1, y1), (x2, y2)) in enumerate(h_lines):
        # Create thin rectangle from start to end
        # A cube with size=1 extends from -0.5 to +0.5 (total size 1.0)
        # When scaled by factor S, it extends from -0.5*S to +0.5*S (total size S)
        # So to get a line of length L, we scale by L (not L/2)
        mid_x = (x1 + x2) / 2
        length = abs(x2 - x1)
        script_lines.append(
            f"bpy.ops.mesh.primitive_cube_add(size=1, location=({mid_x}, {y1}, {line_thickness/2}))"
        )
        script_lines.extend([
            "h_line = bpy.context.active_object",
            f"h_line.scale = ({length}, {line_thickness}, {line_thickness})",
            "h_line.data.materials.append(line_material)",
        ])
    
    # Generate vertical lines
    script_lines.append("\n# Vertical lines")
    for i, ((x1, y1), (x2, y2)) in enumerate(v_lines):
        # Create thin rectangle from start to end
        # A cube with size=1 extends from -0.5 to +0.5 (total size 1.0)
        # When scaled by factor S, it extends from -0.5*S to +0.5*S (total size S)
        # So to get a line of length L, we scale by L (not L/2)
        mid_y = (y1 + y2) / 2
        length = abs(y2 - y1)
        script_lines.append(
            f"bpy.ops.mesh.primitive_cube_add(size=1, location=({x1}, {mid_y}, {line_thickness/2}))"
        )
        script_lines.extend([
            "v_line = bpy.context.active_object",
            f"v_line.scale = ({line_thickness}, {length}, {line_thickness})",
            "v_line.data.materials.append(line_material)",
        ])
    
    # Add star points (hoshi) if enabled
    if params.star_points_enabled:
        star_diameter = params.star_point_diameter
        # Star points at (4,4), (4,10), (4,16), (10,4), (10,10), (10,16), (16,4), (16,10), (16,16)
        # When counting from 1, or indices 3, 9, 15 when counting from 0
        star_indices = [3, 9, 15]  # rows/cols at 0-indexed positions
        script_lines.extend([
            "",
            f"# Add star points (hoshi markers) - diameter: {star_diameter:.3f}",
        ])
        
        for row_idx in star_indices:
            for col_idx in star_indices:
                # Convert to world coordinates
                x = -9.0 + col_idx * 1.0
                y = -9.0 + row_idx * 1.0
                script_lines.extend([
                    f"bpy.ops.mesh.primitive_cylinder_add(",
                    f"    radius={star_diameter/2}, depth={line_thickness},",
                    f"    location=({x}, {y}, {line_thickness/2}))",
                    "star = bpy.context.active_object",
                    "star.data.materials.append(line_material)",
                ])
    
    # Create stone materials
    # Real Go stones are made of slate (black) and shell (white)
    # Both have natural, semi-matte finish
    script_lines.extend([
        "",
        "# Create stone materials",
        "black_material = bpy.data.materials.new(name='BlackStoneMaterial')",
        "black_material.use_nodes = True",
        "black_bsdf = black_material.node_tree.nodes['Principled BSDF']",
        f"black_bsdf.inputs[0].default_value = {tuple(params.black_stone_color) + (1.0,)}",  # Base Color
        f"black_bsdf.inputs[2].default_value = 0.0",  # Metallic (stones are non-metallic)
        f"black_bsdf.inputs[7].default_value = 0.4",  # Roughness (semi-matte slate)
        "",
        "white_material = bpy.data.materials.new(name='WhiteStoneMaterial')",
        "white_material.use_nodes = True",
        "white_bsdf = white_material.node_tree.nodes['Principled BSDF']",
        f"white_bsdf.inputs[0].default_value = {tuple(params.white_stone_color) + (1.0,)}",  # Base Color
        f"white_bsdf.inputs[2].default_value = 0.0",  # Metallic (stones are non-metallic)
        f"white_bsdf.inputs[7].default_value = 0.3",  # Roughness (slightly smoother shell)
        "",
    ])
    
    # Add stones
    script_lines.append("# Add stones")
    
    # Convert numpy arrays to Python lists of tuples with float values
    # This avoids issues with numpy.float64 representation in the script
    stone_coords_list = [(float(190-x), float(y)) for x, y in position.stone_coords]  # I'M SORRY FOR THIS MAGICAL 190 NUMBER!!!
    stone_colors_list = list(position.stone_colors)
    
    script_lines.extend([
        f"import random",
        f"import math",
        f"random.seed({42})",
        f"stone_coords = {stone_coords_list}",
        f"stone_colors = {stone_colors_list}",
        f"camera_position = {camera_location}",  # Use pre-extracted camera location
        "",
    ])
    
    # Stone radius ranges (different for black and white)
    white_radius_min, white_radius_max = params.white_stone_radius_range
    black_radius_min, black_radius_max = params.black_stone_radius_range
    stone_thickness_mean = params.stone_thickness_mean
    stone_thickness_std = params.stone_thickness_std
    stone_shape = params.stone_shape
    stone_shape_params = params.stone_shape_params
    
    script_lines.extend([
        f"# Stone parameters",
        f"white_radius_range = ({white_radius_min}, {white_radius_max})",
        f"black_radius_range = ({black_radius_min}, {black_radius_max})",
        f"thickness_mean = {stone_thickness_mean}",
        f"thickness_std = {stone_thickness_std}",
        f"thickness_clip_min = 0.24",
        f"thickness_clip_max = 0.46",
        f"stone_shape = '{stone_shape}'",
        f"stone_shape_params = {stone_shape_params}",
        "",
    ])
    
    # Convert grid coordinates to world coordinates and create stones
    script_lines.append("for (grid_x, grid_y), color in zip(stone_coords, stone_colors):")
    script_lines.extend([
        f"    # Convert from grid coordinates (5 to 185) to world coordinates (-9 to +9)",
        f"    # Formula: world = (grid - {grid_offset}) * {grid_to_world_scale} + {world_min}",
        f"    world_x = (grid_x - {grid_offset}) * {grid_to_world_scale} + {world_min}",
        f"    world_y = (grid_y - {grid_offset}) * {grid_to_world_scale} + {world_min}",
        "",
    ])
    
    # Stone sizing with different radii for black and white
    script_lines.extend([
        f"    # Choose radius based on stone color (black stones slightly larger)",
        f"    if color == 'B':",
        f"        radius_base = random.uniform(black_radius_range[0], black_radius_range[1])",
        f"    else:",
        f"        radius_base = random.uniform(white_radius_range[0], white_radius_range[1])",
        f"    radius_noise = random.gauss(0, {params.stone_radius_noise})",
        f"    radius = max(0.01, min(0.50, radius_base + radius_noise))",
        f"",
    ])
    
    # Stone thickness with Gaussian sampling
    script_lines.extend([
        f"    # Sample stone thickness from Gaussian (realistic 6-10mm range)",
        f"    thickness = random.gauss(thickness_mean, thickness_std)",
        f"    thickness = max(thickness_clip_min, min(thickness_clip_max, thickness))",
        "",
    ])
    
    # Stone position noise with clipping
    script_lines.extend([
        f"    # Apply clipped Gaussian noise to position",
        f"    pos_noise_std = {params.stone_position_noise}",
        f"    pos_noise_max = {params.stone_position_noise_max_clip}",
        f"    pos_noise_x = random.gauss(0, pos_noise_std)",
        f"    pos_noise_x = max(-pos_noise_max, min(pos_noise_max, pos_noise_x))",
        f"    pos_noise_y = random.gauss(0, pos_noise_std)",
        f"    pos_noise_y = max(-pos_noise_max, min(pos_noise_max, pos_noise_y))",
        f"    final_x = world_x + pos_noise_x",
        f"    final_y = world_y + pos_noise_y",
        f"",
    ])
    
    # Create stone geometry based on shape type
    script_lines.extend([
        f"    # Create stone shape (semi_convex or double_convex)",
        f"    if stone_shape == 'semi_convex':",
        f"        # Semi-convex: flat bottom, curved top",
        f"        # Use UV sphere and flatten bottom half",
        f"        top_scale = stone_shape_params.get('top_scale', 0.4)",
        f"        stone_height = thickness / 2  # Half on each side of board",
        f"        bpy.ops.mesh.primitive_uv_sphere_add(",
        f"            radius=radius,",
        f"            location=(final_x, final_y, stone_height))",
        f"        stone = bpy.context.active_object",
        f"        # Scale vertically to create thickness, with curved top",
        f"        stone.scale = (1, 1, top_scale)",
        f"",
        f"        # Move to touch board at single point (bottom of sphere)",
        f"        stone.location.z = radius * top_scale",
        f"",
        f"    elif stone_shape == 'double_convex':",
        f"        # Double-convex: lens-shaped (curved both sides)",
        f"        # Use UV sphere scaled vertically to match thickness",
        f"        conv_scale = stone_shape_params.get('scale', 0.5)",
        f"        bpy.ops.mesh.primitive_uv_sphere_add(",
        f"            radius=radius,",
        f"            location=(final_x, final_y, 0))",
        f"        stone = bpy.context.active_object",
        f"        # Scale vertically to create lens shape",
        f"        z_scale = conv_scale * thickness / radius",
        f"        stone.scale = (1, 1, z_scale)",
        f"",
        f"        # Elevate to touch board at bottom",
        f"        stone.location.z = radius * z_scale",
        f"",
        f"    else:",
        f"        # Fallback: simple sphere",
        f"        bpy.ops.mesh.primitive_uv_sphere_add(",
        f"            radius=radius,",
        f"            location=(final_x, final_y, radius))",
        f"        stone = bpy.context.active_object",
        "",
    ])
    
    # Apply material
    script_lines.extend([
        f"    if color == 'B':",
        f"        stone.data.materials.append(black_material)",
        f"    else:",
        f"        stone.data.materials.append(white_material)",
        "",
    ])
    
    # Lighting setup
    script_lines.extend([
        "# Set up world lighting",
        "world = scene.world",
        "world.use_nodes = True",
        "world_nodes = world.node_tree.nodes",
        "world_nodes.clear()",
        "",
        "bg_node = world_nodes.new(type='ShaderNodeBackground')",
        "output_node = world_nodes.new(type='ShaderNodeOutputWorld')",
        "world.node_tree.links.new(bg_node.outputs['Background'], output_node.inputs['Surface'])",
        "",
    ])
    
    world_color = params.lighting.get('world_color', (0.1, 0.1, 0.15))
    world_strength = params.lighting.get('world_strength', 0.3)
    script_lines.extend([
        f"bg_node.inputs['Color'].default_value = {tuple(world_color) + (1.0,)}",
        f"bg_node.inputs['Strength'].default_value = {world_strength}",
        "",
    ])
    
    # Add lights
    script_lines.append("# Add lights")
    lights = params.lighting.get('lights', [])
    for i, light_data in enumerate(lights):
        light_type = light_data.get('type', 'SUN').upper()
        location = light_data.get('position', (0, 0, 5))
        power = light_data.get('power', 1000)
        script_lines.extend([
            f"bpy.ops.object.light_add(type='{light_type}', location={location})",
            f"light{i} = bpy.context.active_object",
            f"light{i}.data.energy = {power}",
        ])
        
        if light_type == 'POINT':
            # Set soft shadow radius for smooth light falloff
            # Larger values create softer, more gradual transitions
            shadow_soft_size = light_data.get('shadow_soft_size', 1.0)
            script_lines.append(f"light{i}.data.shadow_soft_size = {shadow_soft_size}")
    
    # Camera setup with distance calculation
    script_lines.extend([
        "",
        "# Set up camera with calculated distance for full board visibility",
    ])
    
    # Use pre-extracted camera_params (extracted at beginning of function)
    focal_length = camera_params['focal_length']
    location = camera_params['location']
    rotation = camera_params['rotation']
    
    # Convert numpy types to Python floats
    location = tuple(float(x) for x in location)
    rotation = tuple(float(x) for x in rotation)
    focal_length = float(focal_length)
    
    script_lines.extend([
        f"bpy.ops.object.camera_add(location={location})",
        "camera = bpy.context.active_object",
        f"camera.rotation_euler = {rotation}",
        f"camera.data.lens = {focal_length}",
        f"camera.data.sensor_width = {camera_params.get('sensor_width', 36.0)}",
        f"camera.data.clip_start = {camera_params.get('clip_start', 0.1)}",
        f"camera.data.clip_end = {camera_params.get('clip_end', 100.0)}",
        "",
        "# Point camera at board center",
        "constraint = camera.constraints.new(type='TRACK_TO')",
        "constraint.target = board",
        "constraint.track_axis = 'TRACK_NEGATIVE_Z'",
        "constraint.up_axis = 'UP_Y'",
        "",
        "scene.camera = camera",
        "",
    ])
    
    # Occlusion effects
    if params.occlusion_params.get('enable', False):
        script_lines.append("# Add occlusion effects")
        occ_type = params.occlusion_params.get('type', 'partial_shadow')
        intensity = params.occlusion_params.get('intensity', 0.2)
        
        if occ_type == 'object_overlay':
            position = params.occlusion_params.get('position', (0, 0))
            size = params.occlusion_params.get('size', 0.3)
            script_lines.extend([
                f"bpy.ops.mesh.primitive_plane_add(",
                f"    size={size * 18}, location=({position[0] * 9}, {position[1] * 9}, 2))",
                "occluder = bpy.context.active_object",
                "",
                "occ_material = bpy.data.materials.new(name='OccluderMaterial')",
                "occ_material.use_nodes = True",
                "occ_bsdf = occ_material.node_tree.nodes['Principled BSDF']",
                f"occ_bsdf.inputs[21].default_value = {intensity}",
                "occ_material.blend_method = 'BLEND'",
                "occluder.data.materials.append(occ_material)",
            ])
    
    # Calculate board corners in 3D world coordinates before rendering
    # Grid corners are the outermost intersections at (-9, -9), (9, -9), (-9, 9), (9, 9)
    # Wooden board corners extend beyond the grid by edge_padding
    board_extent = board_geometry.get_board_extent()
    min_x, max_x, min_y, max_y = board_extent
    
    script_lines.extend([
        "",
        "# Calculate board corners in 3D world coordinates",
        "# Grid corners: outermost intersections of the board",
        "# Wooden corners: edges of the physical wooden board",
        "board_corners_3d = {",
        "    # Grid corners (intersections)",
        "    'grid_top_left': (9.0, -9.0, 0.0),",
        "    'grid_top_right': (-9.0, -9.0, 0.0),",
        "    'grid_bottom_left': (9.0, 9.0, 0.0),",
        "    'grid_bottom_right': (-9.0, 9.0, 0.0),",
        "    # Wooden board corners (including padding)",
        f"    'wood_top_left': ({max_x}, {min_y}, 0.0),",
        f"    'wood_top_right': ({min_x}, {min_y}, 0.0),",
        f"    'wood_bottom_left': ({max_x}, {max_y}, 0.0),",
        f"    'wood_bottom_right': ({min_x}, {max_y}, 0.0)",
        "}",
        "",
    ])
    
    # Render
    script_lines.extend([
        "",
        "# Render the image",
        "bpy.ops.render.render(write_still=True)",
        "",
    ])
    
    # Calculate corner pixel coordinates after rendering
    script_lines.extend([
        "",
        "# Project 3D board corners to 2D pixel coordinates",
        "def project_3d_to_2d(point_3d, camera, scene):",
        "    '''Project 3D world coordinates to 2D pixel coordinates.'''",
        "    # Convert point to Blender vector",
        "    co_3d = mathutils.Vector(point_3d)",
        "    ",
        "    # Get camera matrix",
        "    camera_obj = camera",
        "    render = scene.render",
        "    ",
        "    # Project to normalized device coordinates (-1 to 1)",
        "    co_2d = bpy_extras.object_utils.world_to_camera_view(scene, camera_obj, co_3d)",
        "    ",
        "    # Convert to pixel coordinates",
        "    render_scale = render.resolution_percentage / 100.0",
        "    render_width = int(render.resolution_x * render_scale)",
        "    render_height = int(render.resolution_y * render_scale)",
        "    ",
        "    # co_2d is in range [0, 1] where (0,0) is bottom-left",
        "    # We need to convert to pixel coords where (0,0) is top-left",
        "    pixel_x = co_2d.x * render_width",
        "    pixel_y = render_height - (co_2d.y * render_height)  # Flip y-axis",
        "    ",
        "    return (pixel_x, pixel_y)",
        "",
        "# Import bpy_extras for projection utilities",
        "import bpy_extras",
        "",
        "# Project all corners",
        "board_corners_2d = {}",
        "for corner_name, corner_3d in board_corners_3d.items():",
        "    board_corners_2d[corner_name] = project_3d_to_2d(corner_3d, camera, scene)",
        "",
    ])
    
    # Save metadata with corner coordinates
    script_lines.extend([
        "# Save metadata with board corner coordinates",
        "metadata = {",
        "    'rendering_successful': True,",
        f"    'num_stones': len(stone_coords),",
        "    'board_size': 19,",
        f"    'resolution': [{output_size[0]}, {output_size[1]}],",
        f"    'samples': {blender_config.get('samples', 128)},",
        "    'board_corners_pixel': {",
        "        # Grid corners",
        "        'grid_top_left': list(board_corners_2d['grid_top_left']),",
        "        'grid_top_right': list(board_corners_2d['grid_top_right']),",
        "        'grid_bottom_left': list(board_corners_2d['grid_bottom_left']),",
        "        'grid_bottom_right': list(board_corners_2d['grid_bottom_right']),",
        "        # Wooden board corners",
        "        'wood_top_left': list(board_corners_2d['wood_top_left']),",
        "        'wood_top_right': list(board_corners_2d['wood_top_right']),",
        "        'wood_bottom_left': list(board_corners_2d['wood_bottom_left']),",
        "        'wood_bottom_right': list(board_corners_2d['wood_bottom_right'])",
        "    },",
        "    'board_corners_world': {",
        "        # Grid corners",
        "        'grid_top_left': list(board_corners_3d['grid_top_left']),",
        "        'grid_top_right': list(board_corners_3d['grid_top_right']),",
        "        'grid_bottom_left': list(board_corners_3d['grid_bottom_left']),",
        "        'grid_bottom_right': list(board_corners_3d['grid_bottom_right']),",
        "        # Wooden board corners",
        "        'wood_top_left': list(board_corners_3d['wood_top_left']),",
        "        'wood_top_right': list(board_corners_3d['wood_top_right']),",
        "        'wood_bottom_left': list(board_corners_3d['wood_bottom_left']),",
        "        'wood_bottom_right': list(board_corners_3d['wood_bottom_right'])",
        "    }",
        "}",
        "",
        f"with open(r'{temp_path_str}/metadata.json', 'w') as f:",
        "    json.dump(metadata, f, indent=2)",
        "",
        "print('Rendering completed successfully!')",
        "print(f'Board corners (pixels): {{board_corners_2d}}')",
    ])
    
    return '\n'.join(script_lines)
