using System.IO;
using UnrealBuildTool;

public class ShipSim : ModuleRules
{
	public ShipSim(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] {
			"Core", "CoreUObject", "Engine", "InputCore", "ProceduralMeshComponent", "RenderCore", "RHI", "Json", "AudioMixer", "Slate", "SlateCore"
		});
		PublicIncludePaths.Add(Path.Combine(ModuleDirectory, "SimCore"));
		PublicIncludePaths.Add(Path.Combine(ModuleDirectory, "Game"));
	}
}
