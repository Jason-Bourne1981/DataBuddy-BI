"""Mock data generator for v0.1 demo.

Generates ~1M rows spread across 4 DWD tables + 3 DIM tables.
Pure Python (no pandas); suitable for piping directly into Doris via
aiomysql bulk INSERT or for writing to local files for COPY INTO.

Run: python -m scripts.generate_data --scale 1.0
"""
