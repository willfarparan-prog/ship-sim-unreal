// Spindrift (M_Spindrift, Game/ShipSpindrift): in a gale the wind tears spray
// off the breaking crests and carries it down the wind as white smoke, metres
// up. All of it is worked out here, on the graphics card: one quad for each
// cell of a grid fixed to the sea round the camera (Grid: cells across, metres
// a cell). Each cell throws a puff now and then from a random spot in it, and
// the puff shows only while the foam map (Tools/unreal/foam_accum.hlsl) says a
// crest is breaking at that spot: fresh foam, a second or two old at most. The
// crest runs on down the wind about as fast as the spray blows, so the puffs
// trail off it and fade once it has passed.
// Returns the quad corner's place (cm from the mesh middle: the actor stands
// where the water's mesh does, so the water's parameters apply as they are).
// Corner: UV0, 0..1. Id: UV1, the cell's column and row in the grid.
// Puff: x how much it shows, y a random number for its shape.
Puff = float2(0, 0);
float n = Grid.x, cs = Grid.y;
float3 rel = (Cam - Act) / 100.0;                     // the camera, metres from the mesh middle
float2 camSim = Origin.xy + float2(rel.y, -rel.x);    // sim x east, z south
float2 cell = floor(camSim / cs) + Id - floor(n * 0.5);
float4 h = frac(sin(float4(dot(cell, float2(127.1, 311.7)), dot(cell, float2(269.5, 183.3)),
                           dot(cell, float2(419.2, 371.9)), dot(cell, float2(83.1, 157.3)))) * 43758.5453);
float life = 1.3 + 1.5 * h.x;
float t = SimTime / life + h.y;
float cyc = floor(t), ph = frac(t), age = ph * life;
float2 jit = frac(sin(float2(dot(cell + cyc * 7.13, float2(12.99, 78.23)), dot(cell + cyc * 3.71, float2(39.35, 11.13)))) * 43758.5453);
float2 emit = (cell + jit) * cs;
float2 wdP = normalize(WindDir.xy + float2(1e-5, 0));  // down the wind, Unreal X and Y
float2 wdS = float2(wdP.y, -wdP.x);                    // the same in sim x, z
float2 fuv = (emit - FoamBox.xy) / FoamBox.z + 0.5;
float3 gone = float3(0, 0, -1e7);
if (FoamBox.w < 0.5 || any(fuv < 0.02) || any(fuv > 0.98)) return gone;
float2 fm = FoamMap.SampleLevel(FoamMapSampler, fuv, 0).rg;
float fresh = saturate(fm.r * 1.6 - 0.1) * (1 - smoothstep(0.5, 1.8, fm.g));
float d0 = length(emit - camSim);
float show = fresh * Spume * smoothstep(0.0, 0.1, ph) * pow(1 - ph, 1.4)
           * (1 - smoothstep(0.7, 0.95, d0 / (n * cs * 0.5)));
if (show < 0.004) return gone;

// Blown down the wind (gusting, each a little differently) and lifted as it goes.
float speed = Wind * (0.32 + 0.3 * h.z);
float2 pos = emit + wdS * speed * age + float2(-wdS.y, wdS.x) * (h.w - 0.5) * age * 1.5;
// The water under it, as M_Ocean moves it (ocean_offset.hlsl), and at the crest it left.
float3 shc = ShelterCurve.SampleLevel(ShelterCurveSampler, float2((saturate(Shelter) * 32 + 0.5) / 33, 0.5), 0).rgb;
float ht = 0.5 / 256.0;
float hs[2];
for (int k = 0; k < 2; k++)
{
	float2 q = (k == 0 ? pos : emit) - Origin.xy;
	float2 uv0 = (q + TileOff01.xy) / TileSize.x + ht, uv1 = (q + TileOff01.zw) / TileSize.y + ht, uv2 = (q + TileOff2.xy) / TileSize.z + ht;
	hs[k] = shc.x * (SeaBlend.x * X00.SampleLevel(X00Sampler, uv0, 1).y + SeaBlend.y * X10.SampleLevel(X10Sampler, uv0, 1).y)
	      + shc.y * (SeaBlend.x * X01.SampleLevel(X01Sampler, uv1, 1).y + SeaBlend.y * X11.SampleLevel(X11Sampler, uv1, 1).y)
	      + shc.z * (SeaBlend.x * X02.SampleLevel(X02Sampler, uv2, 1).y + SeaBlend.y * X12.SampleLevel(X12Sampler, uv2, 1).y);
}
// Spindrift skims the water: a metre or two up at most, not a cloud.
float rise = age * (0.15 + 0.35 * h.w);
float y = max(hs[0] + 0.15, lerp(hs[1], hs[0], ph) + 0.1) + rise;
float3 p = float3(Origin.y - pos.y, pos.x - Origin.x, y);  // metres from the mesh middle, Unreal axes

// A streak drawn out along the wind, low and flat, turned to face the camera.
float3 toCam = rel - p;
float dc = length(toCam);
toCam /= max(dc, 1e-3);
show *= smoothstep(4.0, 15.0, dc);  // (none filling the lens)
float sz = 0.7 + 0.6 * h.z;
float sL = (1.2 + 2.5 * ph) * sz * lerp(0.8, 1.2, Spume);  // half its length, down the wind
float sH = (0.25 + 0.4 * ph) * sz;                          // half its height
float3 w3 = float3(wdP, 0);
float3 a1 = w3 - dot(w3, toCam) * toCam;
a1 = length(a1) > 1e-3 ? normalize(a1) : float3(0, 0, 1);
float3 a2 = normalize(cross(toCam, a1));
float2 c = Corner * 2 - 1;
Puff = float2(show, h.w + h.x * 7.0);
return (p + a1 * c.x * sL + a2 * c.y * sH) * 100.0;
