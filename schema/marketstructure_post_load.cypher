// Market Structure KG — run AFTER loading.
// A hierarchy index is fixed when built; adding SUBSIDIARY_OF edges later makes it stale and it is
// ignored. After a reload run: REBUILD HIERARCHY INDEX corporate_tree
//
//   MATCH (e)-[:SUBSIDIARY_OF*0..]->(r:LegalEntity {id: $id}) RETURN count(e)   -- group size, from the index

CREATE HIERARCHY INDEX corporate_tree ON ()-[:SUBSIDIARY_OF]->();
