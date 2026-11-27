def calculate_boq(plot_w, plot_l, builtup_w, builtup_l, rate_per_sqft=1750):
    """
    Calculates instant civil engineering material quantities and cost estimate.
    """
    plot_area = plot_w * plot_l
    builtup_area = round(builtup_w * builtup_l, 2)
    carpet_area = round(builtup_area * 0.82, 2)  # ~82% RERA carpet thumb rule
    total_cost = round(builtup_area * rate_per_sqft, 2)

    # Standard Indian Thumb Rules per sq.ft of Built-up Area
    cement_bags = round(builtup_area * 0.40)        # 0.40 bags/sq.ft
    steel_kg = round(builtup_area * 3.5)            # 3.5 kg/sq.ft
    steel_mt = round(steel_kg / 1000, 2)
    bricks_nos = round(builtup_area * 16)           # 16 bricks/sq.ft (9" + 4.5" walls)
    sand_brass = round(builtup_area * 0.018, 2)     # in Brass
    aggregate_brass = round(builtup_area * 0.013, 2)

    return {
        "Plot Area (sq.ft)": plot_area,
        "Built-up Area (sq.ft)": builtup_area,
        "RERA Carpet Area (sq.ft)": carpet_area,
        "Estimated Civil Cost (₹)": total_cost,
        "Cement (Bags)": cement_bags,
        "Steel (MT)": steel_mt,
        "Bricks / AAC Blocks (Nos)": bricks_nos,
        "Sand (Brass)": sand_brass,
        "Aggregate (Brass)": aggregate_brass,
    }