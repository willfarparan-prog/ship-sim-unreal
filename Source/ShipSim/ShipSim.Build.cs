using System.IO;
using UnrealBuildTool;

public class ShipSim : ModuleRules
{
	public ShipSim(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		// Each file on its own: many keep helpers of the same name in anonymous
		// namespaces, which clash when files are compiled together, and git's
		// list of changed files reshuffles which ones are.
		bUseUnity = false;
		PublicDependencyModuleNames.AddRange(new string[] {
			"Core", "CoreUObject", "Engine", "InputCore", "ProceduralMeshComponent", "RenderCore", "RHI", "Json", "AudioMixer", "Slate", "SlateCore"
		});
		PublicIncludePaths.Add(Path.Combine(ModuleDirectory, "SimCore"));
		PublicIncludePaths.Add(Path.Combine(ModuleDirectory, "Game"));
	}
}
