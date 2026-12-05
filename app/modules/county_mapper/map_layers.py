"""Map layer serialization and styling defaults."""
DEFAULT_STYLES = {
    "choropleth": {"fillOpacity": 0.65, "weight": 1, "color": "#ffffff"},
    "marker": {"radius": 6, "fillOpacity": 0.85},
    "heatmap": {"radius": 22, "blur": 15}
}
def layer_payload(layer):
    return {"id": layer.id, "name": layer.name, "type": layer.layer_type,
            "visible": layer.visible, "style": layer.style_json or {}}
