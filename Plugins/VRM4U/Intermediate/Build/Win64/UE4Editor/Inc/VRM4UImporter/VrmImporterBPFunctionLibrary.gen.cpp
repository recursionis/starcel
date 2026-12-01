// Copyright Epic Games, Inc. All Rights Reserved.
/*===========================================================================
	Generated code exported from UnrealHeaderTool.
	DO NOT modify this manually! Edit the corresponding .h files instead!
===========================================================================*/

#include "UObject/GeneratedCppIncludes.h"
#include "VRM4UImporter/Public/VrmImporterBPFunctionLibrary.h"
#ifdef _MSC_VER
#pragma warning (push)
#pragma warning (disable : 4883)
#endif
PRAGMA_DISABLE_DEPRECATION_WARNINGS
void EmptyLinkFunctionForGeneratedCodeVrmImporterBPFunctionLibrary() {}
// Cross Module References
	VRM4UIMPORTER_API UClass* Z_Construct_UClass_UVrmImporterBPFunctionLibrary_NoRegister();
	VRM4UIMPORTER_API UClass* Z_Construct_UClass_UVrmImporterBPFunctionLibrary();
	ENGINE_API UClass* Z_Construct_UClass_UBlueprintFunctionLibrary();
	UPackage* Z_Construct_UPackage__Script_VRM4UImporter();
	VRM4U_API UScriptStruct* Z_Construct_UScriptStruct_FImportOptionData();
	VRM4U_API UClass* Z_Construct_UClass_UVrmAssetListObject_NoRegister();
// End Cross Module References
	DEFINE_FUNCTION(UVrmImporterBPFunctionLibrary::execImportVRMFileWithOptions)
	{
		P_GET_PROPERTY(FStrProperty,Z_Param_SourceFile);
		P_GET_PROPERTY(FStrProperty,Z_Param_DestinationPackagePath);
		P_GET_STRUCT_REF(FImportOptionData,Z_Param_Out_Options);
		P_FINISH;
		P_NATIVE_BEGIN;
		*(UVrmAssetListObject**)Z_Param__Result=UVrmImporterBPFunctionLibrary::ImportVRMFileWithOptions(Z_Param_SourceFile,Z_Param_DestinationPackagePath,Z_Param_Out_Options);
		P_NATIVE_END;
	}
	void UVrmImporterBPFunctionLibrary::StaticRegisterNativesUVrmImporterBPFunctionLibrary()
	{
		UClass* Class = UVrmImporterBPFunctionLibrary::StaticClass();
		static const FNameNativePtrPair Funcs[] = {
			{ "ImportVRMFileWithOptions", &UVrmImporterBPFunctionLibrary::execImportVRMFileWithOptions },
		};
		FNativeFunctionRegistrar::RegisterFunctions(Class, Funcs, UE_ARRAY_COUNT(Funcs));
	}
	struct Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics
	{
		struct VrmImporterBPFunctionLibrary_eventImportVRMFileWithOptions_Parms
		{
			FString SourceFile;
			FString DestinationPackagePath;
			FImportOptionData Options;
			UVrmAssetListObject* ReturnValue;
		};
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_SourceFile_MetaData[];
#endif
		static const UE4CodeGen_Private::FStrPropertyParams NewProp_SourceFile;
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_DestinationPackagePath_MetaData[];
#endif
		static const UE4CodeGen_Private::FStrPropertyParams NewProp_DestinationPackagePath;
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_Options_MetaData[];
#endif
		static const UE4CodeGen_Private::FStructPropertyParams NewProp_Options;
		static const UE4CodeGen_Private::FObjectPropertyParams NewProp_ReturnValue;
		static const UE4CodeGen_Private::FPropertyParamsBase* const PropPointers[];
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam Function_MetaDataParams[];
#endif
		static const UE4CodeGen_Private::FFunctionParams FuncParams;
	};
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_SourceFile_MetaData[] = {
		{ "NativeConst", "" },
	};
#endif
	const UE4CodeGen_Private::FStrPropertyParams Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_SourceFile = { "SourceFile", nullptr, (EPropertyFlags)0x0010000000000080, UE4CodeGen_Private::EPropertyGenFlags::Str, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(VrmImporterBPFunctionLibrary_eventImportVRMFileWithOptions_Parms, SourceFile), METADATA_PARAMS(Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_SourceFile_MetaData, UE_ARRAY_COUNT(Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_SourceFile_MetaData)) };
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_DestinationPackagePath_MetaData[] = {
		{ "NativeConst", "" },
	};
#endif
	const UE4CodeGen_Private::FStrPropertyParams Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_DestinationPackagePath = { "DestinationPackagePath", nullptr, (EPropertyFlags)0x0010000000000080, UE4CodeGen_Private::EPropertyGenFlags::Str, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(VrmImporterBPFunctionLibrary_eventImportVRMFileWithOptions_Parms, DestinationPackagePath), METADATA_PARAMS(Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_DestinationPackagePath_MetaData, UE_ARRAY_COUNT(Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_DestinationPackagePath_MetaData)) };
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_Options_MetaData[] = {
		{ "NativeConst", "" },
	};
#endif
	const UE4CodeGen_Private::FStructPropertyParams Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_Options = { "Options", nullptr, (EPropertyFlags)0x0010000008000182, UE4CodeGen_Private::EPropertyGenFlags::Struct, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(VrmImporterBPFunctionLibrary_eventImportVRMFileWithOptions_Parms, Options), Z_Construct_UScriptStruct_FImportOptionData, METADATA_PARAMS(Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_Options_MetaData, UE_ARRAY_COUNT(Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_Options_MetaData)) };
	const UE4CodeGen_Private::FObjectPropertyParams Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_ReturnValue = { "ReturnValue", nullptr, (EPropertyFlags)0x0010000000000580, UE4CodeGen_Private::EPropertyGenFlags::Object, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(VrmImporterBPFunctionLibrary_eventImportVRMFileWithOptions_Parms, ReturnValue), Z_Construct_UClass_UVrmAssetListObject_NoRegister, METADATA_PARAMS(nullptr, 0) };
	const UE4CodeGen_Private::FPropertyParamsBase* const Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::PropPointers[] = {
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_SourceFile,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_DestinationPackagePath,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_Options,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::NewProp_ReturnValue,
	};
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::Function_MetaDataParams[] = {
		{ "Category", "VRM4U|Import" },
		{ "Comment", "/**\n\x09 * Imports a VRM4U-supported model or animation file with explicit options without\n\x09 * displaying the import dialog. VRM, VRMA, GLB, and BVH are supported by default.\n\x09 * VRM4U plugin settings can enable additional extensions and all Assimp-supported\n\x09 * formats, including PMX/MMD models.\n\x09 * The destination is a long package name such as /Game/Characters/Alicia.\n\x09 * Generated assets remain dirty and are not saved automatically.\n\x09 *\n\x09 * @param SourceFile Source model or animation file on disk.\n\x09 * @param DestinationPackagePath Package that will contain the generated assets.\n\x09 * @param Options Import settings to apply.\n\x09 * @return The generated VRM asset list, or null when the import fails.\n\x09 */" },
		{ "ModuleRelativePath", "Public/VrmImporterBPFunctionLibrary.h" },
		{ "ToolTip", "Imports a VRM4U-supported model or animation file with explicit options without\ndisplaying the import dialog. VRM, VRMA, GLB, and BVH are supported by default.\nVRM4U plugin settings can enable additional extensions and all Assimp-supported\nformats, including PMX/MMD models.\nThe destination is a long package name such as /Game/Characters/Alicia.\nGenerated assets remain dirty and are not saved automatically.\n\n@param SourceFile Source model or animation file on disk.\n@param DestinationPackagePath Package that will contain the generated assets.\n@param Options Import settings to apply.\n@return The generated VRM asset list, or null when the import fails." },
	};
#endif
	const UE4CodeGen_Private::FFunctionParams Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::FuncParams = { (UObject*(*)())Z_Construct_UClass_UVrmImporterBPFunctionLibrary, nullptr, "ImportVRMFileWithOptions", nullptr, nullptr, sizeof(VrmImporterBPFunctionLibrary_eventImportVRMFileWithOptions_Parms), Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::PropPointers, UE_ARRAY_COUNT(Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::PropPointers), RF_Public|RF_Transient|RF_MarkAsNative, (EFunctionFlags)0x04422401, 0, 0, METADATA_PARAMS(Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::Function_MetaDataParams, UE_ARRAY_COUNT(Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::Function_MetaDataParams)) };
	UFunction* Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions()
	{
		static UFunction* ReturnFunction = nullptr;
		if (!ReturnFunction)
		{
			UE4CodeGen_Private::ConstructUFunction(ReturnFunction, Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions_Statics::FuncParams);
		}
		return ReturnFunction;
	}
	UClass* Z_Construct_UClass_UVrmImporterBPFunctionLibrary_NoRegister()
	{
		return UVrmImporterBPFunctionLibrary::StaticClass();
	}
	struct Z_Construct_UClass_UVrmImporterBPFunctionLibrary_Statics
	{
		static UObject* (*const DependentSingletons[])();
		static const FClassFunctionLinkInfo FuncInfo[];
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam Class_MetaDataParams[];
#endif
		static const FCppClassTypeInfoStatic StaticCppClassTypeInfo;
		static const UE4CodeGen_Private::FClassParams ClassParams;
	};
	UObject* (*const Z_Construct_UClass_UVrmImporterBPFunctionLibrary_Statics::DependentSingletons[])() = {
		(UObject* (*)())Z_Construct_UClass_UBlueprintFunctionLibrary,
		(UObject* (*)())Z_Construct_UPackage__Script_VRM4UImporter,
	};
	const FClassFunctionLinkInfo Z_Construct_UClass_UVrmImporterBPFunctionLibrary_Statics::FuncInfo[] = {
		{ &Z_Construct_UFunction_UVrmImporterBPFunctionLibrary_ImportVRMFileWithOptions, "ImportVRMFileWithOptions" }, // 1194262103
	};
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UClass_UVrmImporterBPFunctionLibrary_Statics::Class_MetaDataParams[] = {
		{ "Comment", "/**\n * Provides non-interactive VRM4U editor import operations.\n */" },
		{ "IncludePath", "VrmImporterBPFunctionLibrary.h" },
		{ "ModuleRelativePath", "Public/VrmImporterBPFunctionLibrary.h" },
		{ "ToolTip", "Provides non-interactive VRM4U editor import operations." },
	};
#endif
	const FCppClassTypeInfoStatic Z_Construct_UClass_UVrmImporterBPFunctionLibrary_Statics::StaticCppClassTypeInfo = {
		TCppClassTypeTraits<UVrmImporterBPFunctionLibrary>::IsAbstract,
	};
	const UE4CodeGen_Private::FClassParams Z_Construct_UClass_UVrmImporterBPFunctionLibrary_Statics::ClassParams = {
		&UVrmImporterBPFunctionLibrary::StaticClass,
		nullptr,
		&StaticCppClassTypeInfo,
		DependentSingletons,
		FuncInfo,
		nullptr,
		nullptr,
		UE_ARRAY_COUNT(DependentSingletons),
		UE_ARRAY_COUNT(FuncInfo),
		0,
		0,
		0x001000A0u,
		METADATA_PARAMS(Z_Construct_UClass_UVrmImporterBPFunctionLibrary_Statics::Class_MetaDataParams, UE_ARRAY_COUNT(Z_Construct_UClass_UVrmImporterBPFunctionLibrary_Statics::Class_MetaDataParams))
	};
	UClass* Z_Construct_UClass_UVrmImporterBPFunctionLibrary()
	{
		static UClass* OuterClass = nullptr;
		if (!OuterClass)
		{
			UE4CodeGen_Private::ConstructUClass(OuterClass, Z_Construct_UClass_UVrmImporterBPFunctionLibrary_Statics::ClassParams);
		}
		return OuterClass;
	}
	IMPLEMENT_CLASS(UVrmImporterBPFunctionLibrary, 3758096650);
	template<> VRM4UIMPORTER_API UClass* StaticClass<UVrmImporterBPFunctionLibrary>()
	{
		return UVrmImporterBPFunctionLibrary::StaticClass();
	}
	static FCompiledInDefer Z_CompiledInDefer_UClass_UVrmImporterBPFunctionLibrary(Z_Construct_UClass_UVrmImporterBPFunctionLibrary, &UVrmImporterBPFunctionLibrary::StaticClass, TEXT("/Script/VRM4UImporter"), TEXT("UVrmImporterBPFunctionLibrary"), false, nullptr, nullptr, nullptr);
	DEFINE_VTABLE_PTR_HELPER_CTOR(UVrmImporterBPFunctionLibrary);
PRAGMA_ENABLE_DEPRECATION_WARNINGS
#ifdef _MSC_VER
#pragma warning (pop)
#endif
