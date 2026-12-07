import io
from minio import Minio
from minio.error import S3Error

class MinioStorageService:
    def __init__(
            self,
            endpoint: str = "127.0.0.1:9000",
            access_key: str = "minioadmin",
            secret_key: str = "minioadmin",
            bucket_name: str = "rag-documents",
            secure: bool = False
    ):
        self.bucket_name = bucket_name
        self.client = Minio(
            endpoint=endpoint,
            access_key=access_key,
            secret_key=secret_key,
            secure=secure
        )
        self._ensure_bucket_exists()

    def _ensure_bucket_exists(self):
        try:
            if not self.client.bucket_exists(self.bucket_name):
                self.client.make_bucket(self.bucket_name)
        except S3Error as e:
            print(f"Warning MinIO bucket check: {e}")

    def upload_file(self, filename: str, file_bytes: bytes, content_type: str = "application/octet-stream") -> str:
        file_stream = io.BytesIO(file_bytes)
        file_length = len(file_bytes)

        self.client.put_object(
            bucket_name=self.bucket_name,
            object_name=filename,
            data=file_stream,
            length=file_length,
            content_type=content_type
        )
        return filename

    def download_file(self, filename: str) -> bytes:
        response = self.client.get_object(self.bucket_name, filename)
        try:
            return response.read()
        finally:
            response.close()
            response.release_conn()

    def list_files(self):
        return list(self.client.list_objects(self.bucket_name))

    def get_file_stat(self, filename: str):
        try:
            return self.client.stat_object(self.bucket_name, filename)
        except S3Error:
            return None

    def delete_file(self, filename: str) -> bool:
        try:
            self.client.remove_object(self.bucket_name, filename)
            return True
        except S3Error as e:
            print(f"Error removing object {filename} from MinIO: {e}")
            return False

