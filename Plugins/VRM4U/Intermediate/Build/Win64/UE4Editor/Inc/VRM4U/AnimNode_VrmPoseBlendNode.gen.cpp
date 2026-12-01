// Copyright Epic Games, Inc. All Rights Reserved.
/*===========================================================================
	Generated code exported from UnrealHeaderTool.
	DO NOT modify this manually! Edit the corresponding .h files instead!
===========================================================================*/

#include "UObject/GeneratedCppIncludes.h"
#include "VRM4U/Public/AnimNode_VrmPoseBlendNode.h"
#ifdef _MSC_VER
#pragma warning (push)
#pragma warning (disable : 4883)
#endif
PRAGMA_DISABLE_DEPRECATION_WARNINGS
void EmptyLinkFunctionForGeneratedCodeAnimNode_VrmPoseBlendNode() {}
// Cross Module References
	VRM4U_API UScriptStruct* Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode();
	UPackage* Z_Construct_UPackage__Script_VRM4U();
	ANIMGRAPHRUNTIME_API UScriptStruct* Z_Construct_UScriptStruct_FAnimNode_PoseBlendNode();
// End Cross Module References

static_assert(std::is_polymorphic<FAnimNode_VrmPoseBlendNode>() == std::is_polymorphic<FAnimNode_PoseBlendNode>(), "USTRUCT FAnimNode_VrmPoseBlendNode cannot be polymorphic unless super FAnimNode_PoseBlendNode is polymorphic");

class UScriptStruct* FAnimNode_VrmPoseBlendNode::StaticStruct()
{
	static class UScriptStruct* Singleton = NULL;
	if (!Singleton)
	{
		extern VRM4U_API uint32 Get_Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Hash();
		Singleton = GetStaticStruct(Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode, Z_Construct_UPackage__Script_VRM4U(), TEXT("AnimNode_VrmPoseBlendNode"), sizeof(FAnimNode_VrmPoseBlendNode), Get_Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Hash());
	}
	return Singleton;
}
template<> VRM4U_API UScriptStruct* StaticStruct<FAnimNode_VrmPoseBlendNode>()
{
	return FAnimNode_VrmPoseBlendNode::StaticStruct();
}
static FCompiledInDeferStruct Z_CompiledInDeferStruct_UScriptStruct_FAnimNode_VrmPoseBlendNode(FAnimNode_VrmPoseBlendNode::StaticStruct, TEXT("/Script/VRM4U"), TEXT("AnimNode_VrmPoseBlendNode"), false, nullptr, nullptr);
static struct FScriptStruct_VRM4U_StaticRegisterNativesFAnimNode_VrmPoseBlendNode
{
	FScriptStruct_VRM4U_StaticRegisterNativesFAnimNode_VrmPoseBlendNode()
	{
		UScriptStruct::DeferCppStructOps<FAnimNode_VrmPoseBlendNode>(FName(TEXT("AnimNode_VrmPoseBlendNode")));
	}
} ScriptStruct_VRM4U_StaticRegisterNativesFAnimNode_VrmPoseBlendNode;
	struct Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics
	{
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam Struct_MetaDataParams[];
#endif
		static void* NewStructOps();
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_EnableAutoSearchMetaData_MetaData[];
#endif
		static void NewProp_EnableAutoSearchMetaData_SetBit(void* Obj);
		static const UE4CodeGen_Private::FBoolPropertyParams NewProp_EnableAutoSearchMetaData;
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_bRemovePoseCurve_MetaData[];
#endif
		static void NewProp_bRemovePoseCurve_SetBit(void* Obj);
		static const UE4CodeGen_Private::FBoolPropertyParams NewProp_bRemovePoseCurve;
		static const UE4CodeGen_Private::FPropertyParamsBase* const PropPointers[];
		static const UE4CodeGen_Private::FStructParams ReturnStructParams;
	};
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::Struct_MetaDataParams[] = {
		{ "BlueprintInternalUseOnly", "true" },
		{ "BlueprintType", "true" },
		{ "Comment", "/**\n*\x09Simple controller that replaces or adds to the translation/rotation of a single bone.\n*/" },
		{ "ModuleRelativePath", "Public/AnimNode_VrmPoseBlendNode.h" },
		{ "ToolTip", "Simple controller that replaces or adds to the translation/rotation of a single bone." },
	};
#endif
	void* Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::NewStructOps()
	{
		return (UScriptStruct::ICppStructOps*)new UScriptStruct::TCppStructOps<FAnimNode_VrmPoseBlendNode>();
	}
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::NewProp_EnableAutoSearchMetaData_MetaData[] = {
		{ "Category", "Skeleton" },
		{ "ModuleRelativePath", "Public/AnimNode_VrmPoseBlendNode.h" },
		{ "PinHiddenByDefault", "" },
	};
#endif
	void Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::NewProp_EnableAutoSearchMetaData_SetBit(void* Obj)
	{
		((FAnimNode_VrmPoseBlendNode*)Obj)->EnableAutoSearchMetaData = 1;
	}
	const UE4CodeGen_Private::FBoolPropertyParams Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::NewProp_EnableAutoSearchMetaData = { "EnableAutoSearchMetaData", nullptr, (EPropertyFlags)0x0010000000000005, UE4CodeGen_Private::EPropertyGenFlags::Bool | UE4CodeGen_Private::EPropertyGenFlags::NativeBool, RF_Public|RF_Transient|RF_MarkAsNative, 1, sizeof(bool), sizeof(FAnimNode_VrmPoseBlendNode), &Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::NewProp_EnableAutoSearchMetaData_SetBit, METADATA_PARAMS(Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::NewProp_EnableAutoSearchMetaData_MetaData, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::NewProp_EnableAutoSearchMetaData_MetaData)) };
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::NewProp_bRemovePoseCurve_MetaData[] = {
		{ "Category", "Skeleton" },
		{ "Comment", "//UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Skeleton, meta=(PinHiddenByDefault))\n//const UVrmMetaObject *VrmMetaObject = nullptr;\n" },
		{ "ModuleRelativePath", "Public/AnimNode_VrmPoseBlendNode.h" },
		{ "PinHiddenByDefault", "" },
		{ "ToolTip", "UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Skeleton, meta=(PinHiddenByDefault))\nconst UVrmMetaObject *VrmMetaObject = nullptr;" },
	};
#endif
	void Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::NewProp_bRemovePoseCurve_SetBit(void* Obj)
	{
		((FAnimNode_VrmPoseBlendNode*)Obj)->bRemovePoseCurve = 1;
	}
	const UE4CodeGen_Private::FBoolPropertyParams Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::NewProp_bRemovePoseCurve = { "bRemovePoseCurve", nullptr, (EPropertyFlags)0x0010000000000005, UE4CodeGen_Private::EPropertyGenFlags::Bool | UE4CodeGen_Private::EPropertyGenFlags::NativeBool, RF_Public|RF_Transient|RF_MarkAsNative, 1, sizeof(bool), sizeof(FAnimNode_VrmPoseBlendNode), &Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::NewProp_bRemovePoseCurve_SetBit, METADATA_PARAMS(Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::NewProp_bRemovePoseCurve_MetaData, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::NewProp_bRemovePoseCurve_MetaData)) };
	const UE4CodeGen_Private::FPropertyParamsBase* const Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::PropPointers[] = {
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::NewProp_EnableAutoSearchMetaData,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::NewProp_bRemovePoseCurve,
	};
	const UE4CodeGen_Private::FStructParams Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::ReturnStructParams = {
		(UObject* (*)())Z_Construct_UPackage__Script_VRM4U,
		Z_Construct_UScriptStruct_FAnimNode_PoseBlendNode,
		&NewStructOps,
		"AnimNode_VrmPoseBlendNode",
		sizeof(FAnimNode_VrmPoseBlendNode),
		alignof(FAnimNode_VrmPoseBlendNode),
		Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::PropPointers,
		UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::PropPointers),
		RF_Public|RF_Transient|RF_MarkAsNative,
		EStructFlags(0x00000201),
		METADATA_PARAMS(Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::Struct_MetaDataParams, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::Struct_MetaDataParams))
	};
	UScriptStruct* Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode()
	{
#if WITH_HOT_RELOAD
		extern uint32 Get_Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Hash();
		UPackage* Outer = Z_Construct_UPackage__Script_VRM4U();
		static UScriptStruct* ReturnStruct = FindExistingStructIfHotReloadOrDynamic(Outer, TEXT("AnimNode_VrmPoseBlendNode"), sizeof(FAnimNode_VrmPoseBlendNode), Get_Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Hash(), false);
#else
		static UScriptStruct* ReturnStruct = nullptr;
#endif
		if (!ReturnStruct)
		{
			UE4CodeGen_Private::ConstructUScriptStruct(ReturnStruct, Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Statics::ReturnStructParams);
		}
		return ReturnStruct;
	}
	uint32 Get_Z_Construct_UScriptStruct_FAnimNode_VrmPoseBlendNode_Hash() { return 2290456689U; }
PRAGMA_ENABLE_DEPRECATION_WARNINGS
#ifdef _MSC_VER
#pragma warning (pop)
#endif
