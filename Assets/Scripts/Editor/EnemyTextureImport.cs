using UnityEditor;

// Ограничивает размер текстур врагов при импорте.
// Камера далеко, враг на экране небольшой, поэтому текстура 4096 не нужна.
// Сами файлы модели не хранятся в репозитории, а это правило — хранится.
public class EnemyTextureImport : AssetPostprocessor
{
    private const string Folder = "Assets/ArtStore3D/Zombie/Texture/";
    private const int MaxSize = 1024;

    private void OnPreprocessTexture()
    {
        if (!assetPath.StartsWith(Folder))
            return;

        TextureImporter importer = (TextureImporter)assetImporter;

        if (importer.maxTextureSize > MaxSize)
            importer.maxTextureSize = MaxSize;
    }
}
