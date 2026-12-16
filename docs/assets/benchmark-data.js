// Public comparisons retrieved 2026-12-16. RBench uses the existing Qwen snapshot.
// Each row is [model, published score, ...component scores]. Rank on the unrounded score.
// EZS-Bench and PAI-Bench-G metrics: Domain, Quality. WorldPhy metrics: R1–R7.
// The three project scores below are self-evaluations. Public sources are linked in each table.
// EZS-Bench: ABot-PhysWorld Table 2, PhysisForcing and ReactWorld Table 2.
// The PhysisForcing row reported in ReactWorld matches PF-Wan14B in all three scores.
// WorldPhy CSV 8ab3ba9d1a2fe2be9ec4640c7361b1d824cf00b8, Generation a38feacfc594af006a969028e07eb53e81f3ed0a.
window.benchmarkRows = {
  ezs: [
    ["Pelican-Unify-2.0", 82.03, 85.96, 78.11],
    ["ReactWorld", 81.87, 86.98, 76.75],
    ["PF-Cosmos", 81.08, 85.2, 76.95],
    ["PF-Wan14B", 80.54, 84.49, 76.58],
    ["ABot-PhysWorld", 80.3, 83.66, 76.94],
    ["Cosmos3-Nano (FT)", 80.29, 83.16, 77.42],
    ["Video-FT (ReactWorld)", 80.05, 83.45, 76.64],
    ["Cosmos3-Nano", 79.96, 84.32, 75.6],
    ["Kling 2.6-Pro", 79.39, 80.72, 78.05],
    ["Wan2.2-A14B (FT)", 79.04, 81.95, 76.12],
    ["WoW-Wan 14B", 77.8, 79.51, 76.09],
    ["Wan2.2-A14B", 77.16, 77.42, 76.89],
    ["GigaWorld-0", 75.49, 78.26, 72.72],
    ["Cosmos-Predict 2.5", 73.94, 76.98, 70.89],
    ["UnifoLM-WMA-0", 62.94, 52.32, 73.55]
  ],
  worldphy: [
    ["Pelican-Unify-2.0", 83.88888888888889, 94.33, 97.33, 99.44, 98.33, 89.56, 89.56, 95.67],
    ["Seedance 2.0", 81.00113765642776, 91.58, 96.59, 99.32, 97.61, 86.01, 85.67, 98.41],
    ["MiniMax H3", 81.0, 97.33, 97.33, 99.0, 97.67, 83.0, 83.33, 98.56],
    ["Kling 3.0", 80.77777777777779, 93.56, 98.44, 99.67, 99.22, 85.11, 84.67, 99.0],
    ["Wan2.2-I2V-A14B", 75.33333333333333, 90.78, 93.33, 95.22, 93.78, 78.67, 78.67, 95.89],
    ["LongCat-Video", 64.66666666666667, 86.33, 89.67, 94.89, 91.22, 70.0, 70.0, 90.44],
    ["Kairos3.1-4B", 60.44444444444444, 87.0, 89.44, 95.0, 92.67, 68.67, 68.67, 81.44],
    ["HunyuanVideo-1.5", 50.55555555555556, 73.11, 84.89, 95.11, 88.44, 59.56, 59.0, 86.67],
    ["Wan2.2-TI2V-5B", 50.0, 68.11, 74.89, 81.78, 77.22, 55.56, 55.78, 76.22],
    ["WoW-1-Wan-14B", 48.77777777777778, 72.78, 68.44, 77.0, 71.56, 54.89, 54.89, 76.67],
    ["Cosmos 3", 48.55555555555556, 64.11, 68.0, 84.78, 72.33, 57.89, 57.22, 88.67],
    ["LTX-2.5 Distilled", 27.11111111111111, 42.89, 56.0, 82.33, 60.44, 39.0, 39.11, 88.56],
    ["LTX-2.5 Dev", 22.77777777777778, 42.0, 43.56, 67.67, 52.0, 33.78, 34.11, 83.11],
    ["CogVideoX1.5-5B", 6.555555555555555, 15.67, 10.89, 22.78, 14.67, 8.89, 8.33, 28.67]
  ],
  pai: [
    ["Pelican-Unify-2.0", 85.04, 91.98, 78.1],
    ["Cosmos3-Super", 83.9, 89.5, 78.2],
    ["Cosmos3-Nano", 83.7, 89.4, 78.1],
    ["Veo-3", 82.1, 86.7, 77.6],
    ["Cosmos3-Edge", 81.1, 84.2, 78.1],
    ["Cosmos-Predict2.5-14B", 81.0, 83.8, 78.1],
    ["Cosmos-Predict2.5-2B", 81.0, 84.0, 77.9],
    ["Wan2.2-I2V-A14B", 80.6, 84.1, 77.2],
    ["Wan2.2-TI2V-5B", 80.4, 83.4, 77.4],
    ["Cosmos-Predict2-14B-Video2World", 80.0, 84.3, 75.8],
    ["Wan2.1-I2V-14B-720P", 79.8, 82.7, 76.8],
    ["Cosmos-Predict2-2B-Video2World", 79.6, 83.9, 75.2],
    ["MAGI-1-24B", 78.5, 80.5, 76.5],
    ["CogVideoX1.5-5B-I2V", 78.3, 80.1, 76.6],
    ["CogVideoX-5b-I2V", 77.9, 79.5, 76.3],
    ["LTX-Video-13B", 77.9, 78.4, 77.4],
    ["HunyuanVideo-I2V", 77.4, 76.8, 78.0],
    ["LTX-Video-2B", 76.9, 76.6, 77.1],
    ["MAGI-1-4.5B", 76.9, 77.4, 76.3],
    ["DynamiCrafter_1024", 69.7, 65.6, 73.7]
  ],
};
