// Copyright Epic Games, Inc. All Rights Reserved.
/*===========================================================================
	Generated code exported from UnrealHeaderTool.
	DO NOT modify this manually! Edit the corresponding .h files instead!
===========================================================================*/

#include "UObject/GeneratedCppIncludes.h"
#include "VRM4U/Public/AnimNode_VrmCurveNormalizer.h"
#ifdef _MSC_VER
#pragma warning (push)
#pragma warning (disable : 4883)
#endif
PRAGMA_DISABLE_DEPRECATION_WARNINGS
void EmptyLinkFunctionForGeneratedCodeAnimNode_VrmCurveNormalizer() {}
// Cross Module References
	VRM4U_API UScriptStruct* Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer();
	UPackage* Z_Construct_UPackage__Script_VRM4U();
	ENGINE_API UScriptStruct* Z_Construct_UScriptStruct_FAnimNode_Base();
	ENGINE_API UScriptStruct* Z_Construct_UScriptStruct_FPoseLink();
	VRM4U_API UScriptStruct* Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup();
// End Cross Module References

static_assert(std::is_polymorphic<FAnimNode_VrmCurveNormalizer>() == std::is_polymorphic<FAnimNode_Base>(), "USTRUCT FAnimNode_VrmCurveNormalizer cannot be polymorphic unless super FAnimNode_Base is polymorphic");

class UScriptStruct* FAnimNode_VrmCurveNormalizer::StaticStruct()
{
	static class UScriptStruct* Singleton = NULL;
	if (!Singleton)
	{
		extern VRM4U_API uint32 Get_Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Hash();
		Singleton = GetStaticStruct(Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer, Z_Construct_UPackage__Script_VRM4U(), TEXT("AnimNode_VrmCurveNormalizer"), sizeof(FAnimNode_VrmCurveNormalizer), Get_Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Hash());
	}
	return Singleton;
}
template<> VRM4U_API UScriptStruct* StaticStruct<FAnimNode_VrmCurveNormalizer>()
{
	return FAnimNode_VrmCurveNormalizer::StaticStruct();
}
static FCompiledInDeferStruct Z_CompiledInDeferStruct_UScriptStruct_FAnimNode_VrmCurveNormalizer(FAnimNode_VrmCurveNormalizer::StaticStruct, TEXT("/Script/VRM4U"), TEXT("AnimNode_VrmCurveNormalizer"), false, nullptr, nullptr);
static struct FScriptStruct_VRM4U_StaticRegisterNativesFAnimNode_VrmCurveNormalizer
{
	FScriptStruct_VRM4U_StaticRegisterNativesFAnimNode_VrmCurveNormalizer()
	{
		UScriptStruct::DeferCppStructOps<FAnimNode_VrmCurveNormalizer>(FName(TEXT("AnimNode_VrmCurveNormalizer")));
	}
} ScriptStruct_VRM4U_StaticRegisterNativesFAnimNode_VrmCurveNormalizer;
	struct Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics
	{
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam Struct_MetaDataParams[];
#endif
		static void* NewStructOps();
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_SourcePose_MetaData[];
#endif
		static const UE4CodeGen_Private::FStructPropertyParams NewProp_SourcePose;
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_bClampPerfectSyncCurves_MetaData[];
#endif
		static void NewProp_bClampPerfectSyncCurves_SetBit(void* Obj);
		static const UE4CodeGen_Private::FBoolPropertyParams NewProp_bClampPerfectSyncCurves;
		static const UE4CodeGen_Private::FStructPropertyParams NewProp_NormalizationGroups_Inner;
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_NormalizationGroups_MetaData[];
#endif
		static const UE4CodeGen_Private::FArrayPropertyParams NewProp_NormalizationGroups;
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_Alpha_MetaData[];
#endif
		static const UE4CodeGen_Private::FFloatPropertyParams NewProp_Alpha;
		static const UE4CodeGen_Private::FPropertyParamsBase* const PropPointers[];
		static const UE4CodeGen_Private::FStructParams ReturnStructParams;
	};
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::Struct_MetaDataParams[] = {
		{ "BlueprintInternalUseOnly", "true" },
		{ "BlueprintType", "true" },
		{ "Comment", "/**\n * Normalizes animation curves after evaluating the input pose.\n *\n * The defaults are conservative PerfectSync/ARKit mouth corrections, but the\n * normalization groups are editable and can be used for arbitrary curves.\n * Place this node after the PoseAsset node, including in a Post Process AnimBP.\n */" },
		{ "ModuleRelativePath", "Public/AnimNode_VrmCurveNormalizer.h" },
		{ "ToolTip", "Normalizes animation curves after evaluating the input pose.\n\nThe defaults are conservative PerfectSync/ARKit mouth corrections, but the\nnormalization groups are editable and can be used for arbitrary curves.\nPlace this node after the PoseAsset node, including in a Post Process AnimBP." },
	};
#endif
	void* Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewStructOps()
	{
		return (UScriptStruct::ICppStructOps*)new UScriptStruct::TCppStructOps<FAnimNode_VrmCurveNormalizer>();
	}
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_SourcePose_MetaData[] = {
		{ "Category", "Links" },
		{ "ModuleRelativePath", "Public/AnimNode_VrmCurveNormalizer.h" },
	};
#endif
	const UE4CodeGen_Private::FStructPropertyParams Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_SourcePose = { "SourcePose", nullptr, (EPropertyFlags)0x0010000000000005, UE4CodeGen_Private::EPropertyGenFlags::Struct, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(FAnimNode_VrmCurveNormalizer, SourcePose), Z_Construct_UScriptStruct_FPoseLink, METADATA_PARAMS(Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_SourcePose_MetaData, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_SourcePose_MetaData)) };
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_bClampPerfectSyncCurves_MetaData[] = {
		{ "Category", "Settings" },
		{ "Comment", "/** Applies the built-in 0-1 clamp to the 52 PerfectSync/ARKit face curves. */" },
		{ "ModuleRelativePath", "Public/AnimNode_VrmCurveNormalizer.h" },
		{ "PinHiddenByDefault", "" },
		{ "ToolTip", "Applies the built-in 0-1 clamp to the 52 PerfectSync/ARKit face curves." },
	};
#endif
	void Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_bClampPerfectSyncCurves_SetBit(void* Obj)
	{
		((FAnimNode_VrmCurveNormalizer*)Obj)->bClampPerfectSyncCurves = 1;
	}
	const UE4CodeGen_Private::FBoolPropertyParams Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_bClampPerfectSyncCurves = { "bClampPerfectSyncCurves", nullptr, (EPropertyFlags)0x0010000000000005, UE4CodeGen_Private::EPropertyGenFlags::Bool | UE4CodeGen_Private::EPropertyGenFlags::NativeBool, RF_Public|RF_Transient|RF_MarkAsNative, 1, sizeof(bool), sizeof(FAnimNode_VrmCurveNormalizer), &Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_bClampPerfectSyncCurves_SetBit, METADATA_PARAMS(Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_bClampPerfectSyncCurves_MetaData, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_bClampPerfectSyncCurves_MetaData)) };
	const UE4CodeGen_Private::FStructPropertyParams Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_NormalizationGroups_Inner = { "NormalizationGroups", nullptr, (EPropertyFlags)0x0000000000000000, UE4CodeGen_Private::EPropertyGenFlags::Struct, RF_Public|RF_Transient|RF_MarkAsNative, 1, 0, Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup, METADATA_PARAMS(nullptr, 0) };
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_NormalizationGroups_MetaData[] = {
		{ "Category", "Settings" },
		{ "ModuleRelativePath", "Public/AnimNode_VrmCurveNormalizer.h" },
		{ "PinHiddenByDefault", "" },
	};
#endif
	const UE4CodeGen_Private::FArrayPropertyParams Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_NormalizationGroups = { "NormalizationGroups", nullptr, (EPropertyFlags)0x0010000000000005, UE4CodeGen_Private::EPropertyGenFlags::Array, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(FAnimNode_VrmCurveNormalizer, NormalizationGroups), EArrayPropertyFlags::None, METADATA_PARAMS(Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_NormalizationGroups_MetaData, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_NormalizationGroups_MetaData)) };
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_Alpha_MetaData[] = {
		{ "Category", "Settings" },
		{ "ClampMax", "1.0" },
		{ "ClampMin", "0.0" },
		{ "Comment", "/** Overall correction amount. */" },
		{ "ModuleRelativePath", "Public/AnimNode_VrmCurveNormalizer.h" },
		{ "PinShownByDefault", "" },
		{ "ToolTip", "Overall correction amount." },
	};
#endif
	const UE4CodeGen_Private::FFloatPropertyParams Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_Alpha = { "Alpha", nullptr, (EPropertyFlags)0x0010000000000005, UE4CodeGen_Private::EPropertyGenFlags::Float, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(FAnimNode_VrmCurveNormalizer, Alpha), METADATA_PARAMS(Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_Alpha_MetaData, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_Alpha_MetaData)) };
	const UE4CodeGen_Private::FPropertyParamsBase* const Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::PropPointers[] = {
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_SourcePose,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_bClampPerfectSyncCurves,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_NormalizationGroups_Inner,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_NormalizationGroups,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::NewProp_Alpha,
	};
	const UE4CodeGen_Private::FStructParams Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::ReturnStructParams = {
		(UObject* (*)())Z_Construct_UPackage__Script_VRM4U,
		Z_Construct_UScriptStruct_FAnimNode_Base,
		&NewStructOps,
		"AnimNode_VrmCurveNormalizer",
		sizeof(FAnimNode_VrmCurveNormalizer),
		alignof(FAnimNode_VrmCurveNormalizer),
		Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::PropPointers,
		UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::PropPointers),
		RF_Public|RF_Transient|RF_MarkAsNative,
		EStructFlags(0x00000201),
		METADATA_PARAMS(Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::Struct_MetaDataParams, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::Struct_MetaDataParams))
	};
	UScriptStruct* Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer()
	{
#if WITH_HOT_RELOAD
		extern uint32 Get_Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Hash();
		UPackage* Outer = Z_Construct_UPackage__Script_VRM4U();
		static UScriptStruct* ReturnStruct = FindExistingStructIfHotReloadOrDynamic(Outer, TEXT("AnimNode_VrmCurveNormalizer"), sizeof(FAnimNode_VrmCurveNormalizer), Get_Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Hash(), false);
#else
		static UScriptStruct* ReturnStruct = nullptr;
#endif
		if (!ReturnStruct)
		{
			UE4CodeGen_Private::ConstructUScriptStruct(ReturnStruct, Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Statics::ReturnStructParams);
		}
		return ReturnStruct;
	}
	uint32 Get_Z_Construct_UScriptStruct_FAnimNode_VrmCurveNormalizer_Hash() { return 3995637951U; }
class UScriptStruct* FVrmCurveNormalizationGroup::StaticStruct()
{
	static class UScriptStruct* Singleton = NULL;
	if (!Singleton)
	{
		extern VRM4U_API uint32 Get_Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Hash();
		Singleton = GetStaticStruct(Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup, Z_Construct_UPackage__Script_VRM4U(), TEXT("VrmCurveNormalizationGroup"), sizeof(FVrmCurveNormalizationGroup), Get_Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Hash());
	}
	return Singleton;
}
template<> VRM4U_API UScriptStruct* StaticStruct<FVrmCurveNormalizationGroup>()
{
	return FVrmCurveNormalizationGroup::StaticStruct();
}
static FCompiledInDeferStruct Z_CompiledInDeferStruct_UScriptStruct_FVrmCurveNormalizationGroup(FVrmCurveNormalizationGroup::StaticStruct, TEXT("/Script/VRM4U"), TEXT("VrmCurveNormalizationGroup"), false, nullptr, nullptr);
static struct FScriptStruct_VRM4U_StaticRegisterNativesFVrmCurveNormalizationGroup
{
	FScriptStruct_VRM4U_StaticRegisterNativesFVrmCurveNormalizationGroup()
	{
		UScriptStruct::DeferCppStructOps<FVrmCurveNormalizationGroup>(FName(TEXT("VrmCurveNormalizationGroup")));
	}
} ScriptStruct_VRM4U_StaticRegisterNativesFVrmCurveNormalizationGroup;
	struct Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics
	{
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam Struct_MetaDataParams[];
#endif
		static void* NewStructOps();
		static const UE4CodeGen_Private::FNamePropertyParams NewProp_CurveNames_Inner;
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_CurveNames_MetaData[];
#endif
		static const UE4CodeGen_Private::FArrayPropertyParams NewProp_CurveNames;
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_MaximumCombinedValue_MetaData[];
#endif
		static const UE4CodeGen_Private::FFloatPropertyParams NewProp_MaximumCombinedValue;
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_Strength_MetaData[];
#endif
		static const UE4CodeGen_Private::FFloatPropertyParams NewProp_Strength;
		static const UE4CodeGen_Private::FPropertyParamsBase* const PropPointers[];
		static const UE4CodeGen_Private::FStructParams ReturnStructParams;
	};
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::Struct_MetaDataParams[] = {
		{ "BlueprintType", "true" },
		{ "ModuleRelativePath", "Public/AnimNode_VrmCurveNormalizer.h" },
	};
#endif
	void* Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewStructOps()
	{
		return (UScriptStruct::ICppStructOps*)new UScriptStruct::TCppStructOps<FVrmCurveNormalizationGroup>();
	}
	const UE4CodeGen_Private::FNamePropertyParams Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_CurveNames_Inner = { "CurveNames", nullptr, (EPropertyFlags)0x0000000000000000, UE4CodeGen_Private::EPropertyGenFlags::Name, RF_Public|RF_Transient|RF_MarkAsNative, 1, 0, METADATA_PARAMS(nullptr, 0) };
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_CurveNames_MetaData[] = {
		{ "Category", "Curve Normalization" },
		{ "Comment", "/** Curves that share the same value budget. Their relative balance is preserved. */" },
		{ "ModuleRelativePath", "Public/AnimNode_VrmCurveNormalizer.h" },
		{ "ToolTip", "Curves that share the same value budget. Their relative balance is preserved." },
	};
#endif
	const UE4CodeGen_Private::FArrayPropertyParams Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_CurveNames = { "CurveNames", nullptr, (EPropertyFlags)0x0010000000000005, UE4CodeGen_Private::EPropertyGenFlags::Array, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(FVrmCurveNormalizationGroup, CurveNames), EArrayPropertyFlags::None, METADATA_PARAMS(Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_CurveNames_MetaData, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_CurveNames_MetaData)) };
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_MaximumCombinedValue_MetaData[] = {
		{ "Category", "Curve Normalization" },
		{ "ClampMin", "0.0" },
		{ "Comment", "/** Maximum sum of all active curves in this group. */" },
		{ "ModuleRelativePath", "Public/AnimNode_VrmCurveNormalizer.h" },
		{ "ToolTip", "Maximum sum of all active curves in this group." },
	};
#endif
	const UE4CodeGen_Private::FFloatPropertyParams Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_MaximumCombinedValue = { "MaximumCombinedValue", nullptr, (EPropertyFlags)0x0010000000000005, UE4CodeGen_Private::EPropertyGenFlags::Float, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(FVrmCurveNormalizationGroup, MaximumCombinedValue), METADATA_PARAMS(Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_MaximumCombinedValue_MetaData, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_MaximumCombinedValue_MetaData)) };
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_Strength_MetaData[] = {
		{ "Category", "Curve Normalization" },
		{ "ClampMax", "1.0" },
		{ "ClampMin", "0.0" },
		{ "Comment", "/** 0 leaves the source unchanged; 1 applies the full normalization. */" },
		{ "ModuleRelativePath", "Public/AnimNode_VrmCurveNormalizer.h" },
		{ "ToolTip", "0 leaves the source unchanged; 1 applies the full normalization." },
	};
#endif
	const UE4CodeGen_Private::FFloatPropertyParams Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_Strength = { "Strength", nullptr, (EPropertyFlags)0x0010000000000005, UE4CodeGen_Private::EPropertyGenFlags::Float, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(FVrmCurveNormalizationGroup, Strength), METADATA_PARAMS(Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_Strength_MetaData, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_Strength_MetaData)) };
	const UE4CodeGen_Private::FPropertyParamsBase* const Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::PropPointers[] = {
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_CurveNames_Inner,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_CurveNames,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_MaximumCombinedValue,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::NewProp_Strength,
	};
	const UE4CodeGen_Private::FStructParams Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::ReturnStructParams = {
		(UObject* (*)())Z_Construct_UPackage__Script_VRM4U,
		nullptr,
		&NewStructOps,
		"VrmCurveNormalizationGroup",
		sizeof(FVrmCurveNormalizationGroup),
		alignof(FVrmCurveNormalizationGroup),
		Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::PropPointers,
		UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::PropPointers),
		RF_Public|RF_Transient|RF_MarkAsNative,
		EStructFlags(0x00000201),
		METADATA_PARAMS(Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::Struct_MetaDataParams, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::Struct_MetaDataParams))
	};
	UScriptStruct* Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup()
	{
#if WITH_HOT_RELOAD
		extern uint32 Get_Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Hash();
		UPackage* Outer = Z_Construct_UPackage__Script_VRM4U();
		static UScriptStruct* ReturnStruct = FindExistingStructIfHotReloadOrDynamic(Outer, TEXT("VrmCurveNormalizationGroup"), sizeof(FVrmCurveNormalizationGroup), Get_Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Hash(), false);
#else
		static UScriptStruct* ReturnStruct = nullptr;
#endif
		if (!ReturnStruct)
		{
			UE4CodeGen_Private::ConstructUScriptStruct(ReturnStruct, Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Statics::ReturnStructParams);
		}
		return ReturnStruct;
	}
	uint32 Get_Z_Construct_UScriptStruct_FVrmCurveNormalizationGroup_Hash() { return 2568508316U; }
PRAGMA_ENABLE_DEPRECATION_WARNINGS
#ifdef _MSC_VER
#pragma warning (pop)
#endif
