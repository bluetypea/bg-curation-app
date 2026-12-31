CREATE TABLE "public"."assets" (
  "id"              uuid                     NOT NULL DEFAULT gen_random_uuid(),
  "batch_name"      text                     NOT NULL,
  "category"        text                     NOT NULL,
  "status"          text                     NOT NULL DEFAULT 'draft'::text,
  "rating"          smallint,
  "notes"           text,
  "prompt"          text                     NOT NULL,
  "negative_prompt" text,
  "seed"            bigint,
  "model_name"      text,
  "ref_image"       text,
  "workflow_json"   jsonb,
  "hf_draft_path"   text                     NOT NULL,
  "hf_perm_path"    text,
  "thumb_path"      text                     NOT NULL,
  "created_at"      timestamp with time zone NOT NULL DEFAULT now(),
  "updated_at"      timestamp with time zone NOT NULL DEFAULT now(),
  "kind"            text,
  "theme"           text,
  "subtag"          text,
  "time_of_day"     text,
  "width"           integer,
  "height"          integer,
  CONSTRAINT "assets_height_check" CHECK ((height > 0)),
  CONSTRAINT "assets_kind_check" CHECK ((kind = ANY (ARRAY['pano'::text, 'normal'::text, 'prop'::text]))),
  CONSTRAINT "assets_pkey" PRIMARY KEY (id),
  CONSTRAINT "assets_rating_check" CHECK (((rating >= 1) AND (rating <= 5))),
  CONSTRAINT "assets_status_check" CHECK ((status = ANY (ARRAY['draft'::text, 'approved'::text, 'rejected'::text, 'promoted'::text, 'ragu'::text]))),
  CONSTRAINT "assets_width_check" CHECK ((width > 0))
);

ALTER TABLE "public"."assets"
  ENABLE ROW LEVEL SECURITY;

CREATE INDEX assets_batch_idx ON public.assets USING btree (batch_name);

CREATE INDEX assets_category_idx ON public.assets USING btree (category);

CREATE INDEX assets_created_at_idx ON public.assets USING btree (created_at DESC);

CREATE INDEX assets_kind_category_idx ON public.assets USING btree (kind, category);

CREATE INDEX assets_kind_theme_idx ON public.assets USING btree (kind, theme);

CREATE INDEX assets_status_idx ON public.assets USING btree (status);

CREATE INDEX assets_status_rating_idx ON public.assets USING btree (status, rating);

CREATE INDEX assets_subtag_idx ON public.assets USING btree (subtag);

CREATE TRIGGER assets_set_updated_at
  BEFORE UPDATE ON public.assets
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

CREATE POLICY "Admin only access" ON "public"."assets"
  FOR ALL
  TO "authenticated"
  USING (true)
  WITH CHECK (true);

COMMENT ON COLUMN "public"."assets"."height" IS 'Tinggi gambar akhir dalam piksel (mis. 2160, 1536, atau 2048)';

COMMENT ON COLUMN "public"."assets"."kind" IS 'Kelompok besar: pano (BG panjang), normal (BG biasa 16:9), prop';

COMMENT ON COLUMN "public"."assets"."subtag" IS 'Sub-kelompok di dalam tema; UI hanya menampilkannya bila isinya lebih dari 5 gambar';

COMMENT ON COLUMN "public"."assets"."theme" IS 'Tema di dalam kind, mis. Kampung & Hunian atau Interior';

COMMENT ON COLUMN "public"."assets"."time_of_day" IS 'Waktu adegan: pagi, siang, sore, malam, atau netral';

COMMENT ON COLUMN "public"."assets"."width" IS 'Lebar gambar akhir dalam piksel (mis. 3840)';

REVOKE ALL ON TABLE "public"."assets" FROM "anon";

GRANT MAINTAIN, REFERENCES, TRIGGER, TRUNCATE ON TABLE "public"."assets" TO "anon";

GRANT DELETE, INSERT, MAINTAIN, REFERENCES, SELECT, TRIGGER, TRUNCATE, UPDATE ON TABLE "public"."assets" TO "authenticated";

REVOKE ALL ON TABLE "public"."assets" FROM "postgres";

GRANT DELETE, INSERT, MAINTAIN, REFERENCES, SELECT, TRIGGER, TRUNCATE, UPDATE ON TABLE "public"."assets" TO "postgres";

GRANT DELETE, INSERT, MAINTAIN, REFERENCES, SELECT, TRIGGER, TRUNCATE, UPDATE ON TABLE "public"."assets" TO "service_role";
