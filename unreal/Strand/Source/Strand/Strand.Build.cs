using UnrealBuildTool;
using System.IO;

public class Strand : ModuleRules
{
	public Strand(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		bUseUnity = false;      // Core/ is plain C++ with its own helpers; keep each file on its own
		PublicIncludePaths.Add(ModuleDirectory);
		PublicIncludePaths.Add(Path.Combine(ModuleDirectory, "Core"));
		PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "DeveloperSettings", "InputCore", "MeshDescription", "StaticMeshDescription", "RHI", "RenderCore", "Slate", "SlateCore", "ImageCore" });
		PrivateDependencyModuleNames.Add("ApplicationCore");
		if (Target.Platform == UnrealTargetPlatform.Win64) PublicSystemLibraries.AddRange(new[] { "hid.lib", "user32.lib" });      // the PlayStation controller
	}
}
