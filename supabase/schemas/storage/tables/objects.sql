CREATE POLICY "thumbnails delete authenticated" ON "storage"."objects"
  FOR DELETE
  TO "authenticated"
  USING ((bucket_id = 'thumbnails'::text));

CREATE POLICY "thumbnails insert authenticated" ON "storage"."objects"
  FOR INSERT
  TO "authenticated"
  WITH CHECK ((bucket_id = 'thumbnails'::text));

CREATE POLICY "thumbnails select authenticated" ON "storage"."objects"
  FOR SELECT
  TO "authenticated"
  USING ((bucket_id = 'thumbnails'::text));

CREATE POLICY "thumbnails update authenticated" ON "storage"."objects"
  FOR UPDATE
  TO "authenticated"
  USING ((bucket_id = 'thumbnails'::text))
  WITH CHECK ((bucket_id = 'thumbnails'::text));
